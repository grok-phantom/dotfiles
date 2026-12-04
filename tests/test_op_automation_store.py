"""op-automation-store: atomic store and rotation of the service account token, against fake op and systemd-creds."""
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/'home/bin/executable_op-automation-store'
# Behaviour switches are files under $TEST_ROOT: op-fail / op-empty, creds-version, creds-fail / creds-empty.
FAKE_OP = '''#!/bin/sh
echo "$*" > "$TEST_ROOT/op-args"
if [ -f "$TEST_ROOT/op-fail" ]; then printf 'ops_part'; exit 1; fi
[ -f "$TEST_ROOT/op-empty" ] && exit 0
echo ops_new-token
'''
FAKE_CREDS = '''#!/bin/sh
case "$1" in
  --version) echo "systemd $(cat "$TEST_ROOT/creds-version") (fake)"; exit 0 ;;
esac
echo "$*" > "$TEST_ROOT/creds-args"
out=$(eval echo "\\${$#}")
if [ -f "$TEST_ROOT/creds-fail" ]; then printf 'ENC:partial' > "$out"; exit 1; fi
[ -f "$TEST_ROOT/creds-empty" ] && exit 0
printf 'ENC:%s' "$(cat)" > "$out"
'''


class OpAutomationStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root/'home'
        self.home.mkdir()
        self.dir = self.home/'.config/op'
        self.bin = self.root/'bin'
        self.bin.mkdir()
        for name, text in (('op', FAKE_OP), ('systemd-creds', FAKE_CREDS)):
            (self.bin/name).write_text(text)
            (self.bin/name).chmod(0o755)
        (self.root/'creds-version').write_text('259\n')
        self.env = {'HOME': str(self.home), 'PATH': f'{self.bin}:/usr/bin:/bin', 'TEST_ROOT': str(self.root)}

    def run_(self, *args, okay=True):
        result = subprocess.run(['sh', SCRIPT, *args], env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, okay, result.stdout + result.stderr)
        self.assertNotIn('ops_', result.stdout + result.stderr)  # the token is never printed
        return result

    def flag(self, name):
        (self.root/name).touch()

    def mode(self, path):
        return stat.S_IMODE(path.stat().st_mode)

    def old(self, name, mode=0o640):
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.dir/name
        path.write_text('old\n')
        path.chmod(mode)
        return path

    def assert_no_temp(self):
        self.assertEqual(sorted(p.name for p in self.dir.glob('.service-account.*')), [])

    def test_file_store_creates_a_private_directory_and_file(self):
        self.assertFalse(self.dir.exists())
        self.run_('--file', 'op://Vault/Service Account/credential')
        token = self.dir/'service-account-token'
        self.assertEqual(token.read_text(), 'ops_new-token\n')
        self.assertEqual((self.mode(self.dir), self.mode(token)), (0o700, 0o600))
        self.assertEqual((self.root/'op-args').read_text(), 'read op://Vault/Service Account/credential\n')
        self.assert_no_temp()

    def test_rotation_replaces_the_old_file_and_its_permissions(self):
        token = self.old('service-account-token', 0o644)
        self.run_('--file', 'op://v/i/f')
        self.assertEqual((token.read_text(), self.mode(token)), ('ops_new-token\n', 0o600))

    def test_read_failure_or_empty_output_keeps_the_old_file(self):
        token = self.old('service-account-token')
        self.flag('op-fail')
        self.assertIn('op read failed', self.run_('--file', 'op://v/i/f', okay=False).stderr)
        (self.root/'op-fail').unlink()
        self.flag('op-empty')
        self.assertIn('returned nothing', self.run_('--file', 'op://v/i/f', okay=False).stderr)
        self.assertEqual((token.read_text(), self.mode(token)), ('old\n', 0o640))
        self.assert_no_temp()

    def test_read_failure_without_a_directory_leaves_no_token(self):
        self.flag('op-fail')
        self.run_('--file', 'op://v/i/f', okay=False)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), [])

    def test_cred_store_encrypts_for_the_user(self):
        self.run_('--cred', 'op://v/i/f')
        cred = self.dir/'service-account.cred'
        self.assertEqual((cred.read_text(), self.mode(cred)), ('ENC:ops_new-token', 0o600))
        args = (self.root/'creds-args').read_text().split()
        self.assertEqual(args[:4], ['encrypt', '--user', '--name=op-service-account', '-'])
        self.assertFalse((self.dir/'service-account-token').exists())
        self.assert_no_temp()

    def test_encrypt_failure_with_partial_output_or_empty_output_keeps_the_old_cred(self):
        cred = self.old('service-account.cred', 0o600)
        for flag in ('creds-fail', 'creds-empty'):
            self.flag(flag)
            self.run_('--cred', 'op://v/i/f', okay=False)
            (self.root/flag).unlink()
            self.assertEqual((cred.read_text(), self.mode(cred)), ('old\n', 0o600))
            self.assert_no_temp()

    def test_systemd_before_256_uses_the_file_and_refuses_cred(self):
        (self.root/'creds-version').write_text('255\n')
        self.assertIn('systemd 256', self.run_('--cred', 'op://v/i/f', okay=False).stderr)
        self.run_('op://v/i/f')
        self.assertTrue((self.dir/'service-account-token').exists())
        self.assertFalse((self.dir/'service-account.cred').exists())

    def test_default_picks_cred_where_supported_and_warns_about_a_shadowing_cred(self):
        self.run_('op://v/i/f')
        self.assertTrue((self.dir/'service-account.cred').exists())
        note = self.run_('--file', 'op://v/i/f').stderr
        self.assertIn('reads it first', note)

    def test_usage_errors(self):
        for args in ((), ('--file',), ('--cred', ''), ('--other', 'op://v/i/f'), ('a', 'b'), ('--file', '--help'),
                     ('--cred', '-h'), ('op:/v/i/f',), ('op://',), ('read',)):
            self.assertIn('usage', self.run_(*args, okay=False).stderr, args)
        self.assertFalse((self.root/'op-args').exists())  # op never ran

    def test_help_prints_usage_and_never_touches_the_token(self):
        token = self.old('service-account-token', 0o600)
        cred = self.old('service-account.cred', 0o600)
        for flag in ('--help', '-h'):
            result = self.run_(flag)
            self.assertIn('usage', result.stdout)
        self.assertFalse((self.root/'op-args').exists())
        for path in (token, cred):
            self.assertEqual((path.read_text(), self.mode(path)), ('old\n', 0o600))
        self.assert_no_temp()


if __name__ == '__main__':
    unittest.main()
