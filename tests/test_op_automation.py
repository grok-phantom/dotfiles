"""op-automation: where the 1Password service account token comes from, against fake files and tools."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/'home/bin/executable_op-automation'


class OpAutomationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root/'home'
        (self.home/'.config/op').mkdir(parents=True)
        self.bin = self.root/'bin'
        self.bin.mkdir()
        # The wrapped command reports the token it received; a fake systemd-creds records its arguments.
        self.tool('show-token', '#!/bin/sh\nprintf "%s|%s\\n" "$OP_SERVICE_ACCOUNT_TOKEN" "$*"\n')
        self.tool('systemd-creds', '#!/bin/sh\necho "$*" > "$TEST_ROOT/creds-args"\n'
                                   '[ -f "$TEST_ROOT/creds-fail" ] && exit 1\necho from-cred\n')
        self.env = {'HOME': str(self.home), 'PATH': f'{self.bin}:/usr/bin:/bin', 'TEST_ROOT': str(self.root)}

    def tool(self, name, text):
        path = self.bin/name
        path.write_text(text)
        path.chmod(0o755)

    def run_(self, *args, okay=True, env=None):
        result = subprocess.run(['sh', SCRIPT, *args], env={**self.env, **(env or {})},
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, okay, result.stdout + result.stderr)
        return result

    def token_file(self, text='from-file\n', mode=0o600):
        path = self.home/'.config/op/service-account-token'
        path.write_text(text)
        path.chmod(mode)

    def test_environment_token_wins_and_arguments_pass_through(self):
        self.token_file()
        out = self.run_('show-token', 'read', 'op://v/i/f', env={'OP_SERVICE_ACCOUNT_TOKEN': 'from-env'}).stdout
        self.assertEqual(out, 'from-env|read op://v/i/f\n')

    def test_encrypted_credential_comes_before_the_plain_file(self):
        self.token_file()
        (self.home/'.config/op/service-account.cred').write_text('blob')
        self.assertEqual(self.run_('show-token').stdout, 'from-cred|\n')
        self.assertIn('--name=op-service-account', (self.root/'creds-args').read_text())

    def test_failed_decrypt_stops_instead_of_falling_back(self):
        self.token_file()
        (self.home/'.config/op/service-account.cred').write_text('blob')
        (self.root/'creds-fail').touch()
        self.assertIn('cannot decrypt', self.run_('show-token', okay=False).stderr)

    def test_plain_file_must_be_private_and_non_empty(self):
        self.token_file()
        self.assertEqual(self.run_('show-token').stdout, 'from-file|\n')
        self.token_file(mode=0o644)
        self.assertIn('0600', self.run_('show-token', okay=False).stderr)
        self.token_file(text='')
        self.assertIn('empty', self.run_('show-token', okay=False).stderr)

    def test_missing_token_or_command_is_an_error(self):
        self.assertIn('no service account token', self.run_('show-token', okay=False).stderr)
        self.assertIn('usage', self.run_(okay=False).stderr)


if __name__ == '__main__':
    unittest.main()
