"""Exercise the Linux clipboard fallback through a private controlling terminal."""
import base64
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FUNCTIONS = ROOT / 'home/private_dot_config/zsh/conf.d/30-functions.zsh'
RELATIVE = r'file with space\new'
OSC52 = b'\x1b]52;'


@unittest.skipUnless(sys.platform.startswith('linux'), 'requires Linux util-linux script')
class CopypathTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        (self.home / RELATIVE).touch()
        config = self.home / 'chezmoi.json'
        config.write_text('{"data":{"profile":"full"}}')
        rendered = subprocess.check_output(
            ['chezmoi', '--source', ROOT / 'home', '--config', config, 'execute-template',
             '--file', ROOT / 'home/dot_zshrc.tmpl'],
            env={'HOME': str(self.home), 'PATH': os.environ['PATH']}, timeout=10)
        (self.home / '.zshrc').write_bytes(rendered)

        # Model only the upstream hooks. The repository startup must load its
        # own implementations after the plugin, or the sentinel status escapes.
        omz = self.home / '.oh-my-zsh'
        omz.mkdir()
        (omz / 'oh-my-zsh.sh').write_text('''
detect-clipboard() { return 1 }
clipcopy() { return 90 }
if (( ${plugins[(Ie)copypath]} )); then
  copypath() { return 91 }
fi
''')
        conf = self.home / '.config/zsh/conf.d'
        conf.mkdir(parents=True)
        (conf / FUNCTIONS.name).symlink_to(FUNCTIONS)
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'base64').symlink_to(shutil.which('base64'))

    def copy(self, term):
        env = dict(HOME=str(self.home), PATH=str(self.home / 'bin'), TERM=term,
                   SHELL='/bin/sh', TEST_ZSH=shutil.which('zsh'), RELATIVE=RELATIVE)
        # script allocates the controlling PTY and -e returns the child's status.
        # Capture its transcript as bytes, including on assertion failures.
        command = """exec "$TEST_ZSH" -di -c 'copypath "$RELATIVE" > copied.out'"""
        result = subprocess.run(['/usr/bin/script', '-qec', command, '/dev/null'],
                                cwd=self.home, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        self.assertNotIn(OSC52, (self.home / 'copied.out').read_bytes())
        return result.returncode, result.stdout

    def test_xterm_copies_exact_path_to_controlling_terminal(self):
        status, terminal = self.copy('xterm-256color')
        self.assertEqual(status, 0, terminal)
        self.assertEqual(terminal.count(OSC52), 1, terminal)
        frame = terminal.split(OSC52, 1)[1]
        self.assertTrue(frame.startswith(b'c;'), frame)
        payload, bell, _ = frame[2:].partition(b'\x07')
        self.assertTrue(bell, frame)
        self.assertEqual(base64.b64decode(payload, validate=True),
                         os.fsencode(self.home / RELATIVE))

    def test_dumb_fails_without_sending_a_clipboard_frame(self):
        status, terminal = self.copy('dumb')
        self.assertEqual(status, 1, terminal)
        self.assertIn(b'no clipboard backend or OSC 52 terminal capability', terminal)
        self.assertNotIn(OSC52, terminal)
