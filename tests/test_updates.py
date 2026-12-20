"""No host installations: temporary homes/repos and mock network/package tools only."""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / 'scripts' / name))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


UPDATE = load('dotfiles')
SOFTWARE = load('software')


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='dotfiles-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.target = self.root / 'target'
        self.bin = self.root / 'bin'
        for path in (self.repo / 'home', self.target, self.bin):
            path.mkdir(parents=True)
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps({'data': {'ephemeral': False, 'company': False,
            'homebrew': True, 'sudo': False, 'osid': 'darwin', 'email': ''}}))
        self.env = dict(os.environ, HOME=str(self.target), XDG_CONFIG_HOME=str(self.root/'config'),
            XDG_CACHE_HOME=str(self.root/'cache'), GIT_CONFIG_GLOBAL='/dev/null',
            GIT_CONFIG_SYSTEM='/dev/null', PYTHONDONTWRITEBYTECODE='1',
            PATH=str(self.bin)+os.pathsep+os.environ['PATH'], TEST_ROOT=str(self.root))
        (self.repo / '.chezmoiroot').write_text('home\n')
        (self.repo / 'home/dot_probe').write_text('before\n')
        self.git('init', '-b', 'main')
        self.commit()
        self.options = ['--repo', self.repo, '--target', self.target, '--config', self.config,
                        '--state', self.root/'state.boltdb', '--cache', self.root/'cache']
        # Accidental software/network commands fail and leave evidence.
        for command in ('brew', 'curl', 'sudo', 'chsh', 'usermod', 'apt-get', 'ya', 'defaults'):
            self.mock(command, 'echo "$0 $*" >> "$TEST_ROOT/unexpected"\nexit 97\n')

    def cmd(self, args, okay=True, env=None):
        result = subprocess.run([str(x) for x in args], env=env or self.env, capture_output=True, text=True)
        if okay:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def git(self, *args):
        return self.cmd(['git', '-C', self.repo, '-c', 'core.hooksPath=/dev/null',
            '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
            '-c', 'commit.gpgsign=false', *args]).stdout.strip()

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-m', 'fixture')

    def cli(self, *args, okay=True):
        return self.cmd([sys.executable, ROOT/'scripts/dotfiles', *args, *self.options], okay=okay)

    def apply(self, *args):
        self.cli('apply', *args)

    def mock(self, name, content):
        path = self.bin/name
        path.write_text('#!/bin/sh\nset -eu\n'+content)
        path.chmod(0o755)

    def software(self, *args, okay=True):
        return self.cmd([sys.executable, ROOT/'scripts/software', *args, '--repo', self.repo,
                        '--target', self.target, '--config', self.config], okay=okay)


class UpdateTests(Fixture):
    def test_status_and_diff_are_read_only_even_when_source_is_dirty(self):
        (self.repo/'home/dot_probe').write_text('edited\n')
        status = self.cli('status').stdout
        self.assertIn('.probe', status)
        diff = self.cli('diff').stdout
        self.assertIn('edited', diff)
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertFalse((self.root/'unexpected').exists())

    def test_default_status_read_only(self):
        self.cli()
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertFalse((self.root/'unexpected').exists())

    def test_apply_dry_run_makes_no_writes(self):
        output = self.cli('apply', '--dry-run').stdout
        self.assertIn('.probe', output)
        self.assertFalse((self.target/'.probe').exists())
        self.assertFalse((self.root/'unexpected').exists())

    def test_apply_verify_repeat(self):
        self.cli('apply')
        self.cli('verify')
        self.cli('apply')
        self.assertEqual((self.target/'.probe').read_text(), 'before\n')
        self.assertFalse((self.root/'unexpected').exists())

    def test_default_profile_respects_chezmoi_config(self):
        (self.repo/'home/dot_optional').write_text('full only\n')
        (self.repo/'home/.chezmoiignore.tmpl').write_text('{{ if ne (get . "profile") "full" }}.optional\n{{ end }}')
        self.commit()
        self.config.write_text(json.dumps({'data': {'profile': 'core', 'ephemeral': False,
            'company': False, 'homebrew': True, 'sudo': False, 'osid': 'darwin', 'email': ''}}))
        self.cli('apply')
        self.assertTrue((self.target/'.probe').exists())
        self.assertFalse((self.target/'.optional').exists())

    def test_no_externals_skips_external_template_offline(self):
        (self.repo/'home/.chezmoiexternal.toml.tmpl').write_text(
            '{{- if not (get . "skip_externals") -}}\n'
            '[".ext/test"]\n'
            '    type = "archive"\n'
            '    url = "https://127.0.0.1:1/unreachable.tar.gz"\n'
            '    checksum.sha256 = "' + '0'*64 + '"\n'
            '{{- end -}}\n')
        self.commit()
        self.cli('status', '--no-externals')
        self.cli('apply', '--no-externals')
        self.cli('verify', '--no-externals')
        self.assertTrue((self.target/'.probe').exists())
        self.assertFalse((self.target/'.ext/test').exists())

    def test_apply_pull_fast_forwards_and_refuses_dirty_or_non_ff(self):
        remote = self.root/'remote.git'
        self.cmd(['git', 'clone', '--bare', self.repo, remote])
        self.git('remote', 'add', 'origin', str(remote))
        base = self.git('rev-parse', 'HEAD')
        self.git('switch', '-c', 'candidate')
        (self.repo/'home/dot_probe').write_text('after\n')
        self.commit()
        candidate = self.git('rev-parse', 'HEAD')
        self.git('push', 'origin', 'candidate:main')
        self.git('switch', 'main')
        self.cli('fetch')
        self.assertEqual(self.git('rev-parse', 'HEAD'), base)
        (self.repo/'home/dot_probe').write_text('dirty\n')
        self.assertIn('Dirty source', self.cli('apply', '--pull', okay=False).stderr)
        self.git('checkout', '--', 'home/dot_probe')
        self.cli('apply', '--pull')
        self.assertEqual(self.git('rev-parse', 'HEAD'), candidate)
        self.assertEqual((self.target/'.probe').read_text(), 'after\n')
        # Non-fast-forward FETCH_HEAD fails cleanly.
        self.git('switch', '-c', 'side', base)
        (self.repo/'home/dot_probe').write_text('side\n')
        self.commit()
        side = self.git('rev-parse', 'HEAD')
        self.git('switch', 'main')
        (self.repo/'home/dot_probe').write_text('diverged\n')
        self.commit()
        (self.repo/'.git/FETCH_HEAD').write_text(f'{side}\t\tbranch main of {remote}\n')
        self.cli('apply', '--pull', okay=False)
        # Combining --pull with --dry-run must be rejected without advancing HEAD.
        head_before = self.git('rev-parse', 'HEAD')
        self.assertIn('--pull cannot be combined with --dry-run', self.cli('apply', '--pull', '--dry-run', okay=False).stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD'), head_before)

    def test_fetch_failure_does_not_apply(self):
        before = self.git('rev-parse', 'HEAD')
        self.git('remote', 'add', 'offline', str(self.root/'missing-remote'))
        self.cli('fetch', '--remote', 'offline', okay=False)
        self.assertEqual(self.git('rev-parse', 'HEAD'), before)
        self.assertFalse((self.target/'.probe').exists())

    def test_fetch_only_without_applying(self):
        remote = self.root/'remote.git'
        self.cmd(['git', 'clone', '--bare', self.repo, remote])
        self.git('remote', 'add', 'origin', str(remote))
        before = self.git('rev-parse', 'HEAD')
        self.cli('fetch')
        self.assertEqual(self.git('rev-parse', 'HEAD'), before)
        self.assertFalse((self.target/'.probe').exists())

    def test_apply_refuses_root(self):
        args = types.SimpleNamespace(command='apply', repo=self.repo, target=self.target, config=self.config,
                                     profile=None, no_externals=False, dry_run=False, pull=False,
                                     state=self.root/'state.boltdb', cache=self.root/'cache',
                                     remote='origin', branch='main', diagnostic_dir=None)
        with patch.object(UPDATE.os, 'geteuid', return_value=0):
            with self.assertRaisesRegex(UPDATE.Stop, 'without sudo'):
                UPDATE.dispatch(args)

    def test_unsupported_os_arch(self):
        for system, arch in [('Windows', 'x86_64'), ('Linux', 'riscv64'), ('Darwin', 'aarch64')]:
            with patch.object(UPDATE.common.platform, 'system', return_value=system), patch.object(UPDATE.common.platform, 'machine', return_value=arch):
                with self.assertRaises(UPDATE.Stop):
                    UPDATE.host()

    def test_timeout_is_a_controlled_stop(self):
        with self.assertRaisesRegex(UPDATE.Stop, 'timed out'):
            UPDATE.run([sys.executable, '-c', 'import time; time.sleep(10)'], timeout=0.05)

    def test_cancellation_stops_child_before_it_can_write(self):
        for signum in (signal.SIGINT, signal.SIGTERM):
            ready = self.root/f'ready-{signum}'
            marker = self.root/f'continued-{signum}'
            child = f'from pathlib import Path;import time;Path({str(ready)!r}).touch();time.sleep(1);Path({str(marker)!r}).touch()'
            parent = f'import runpy,sys;m=runpy.run_path({str(ROOT/"scripts/dotfiles")!r});m["run"]([sys.executable,"-c",{child!r}])'
            process = subprocess.Popen([sys.executable,'-c',parent],env=self.env,
                                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                deadline = time.monotonic()+5
                while not ready.exists() and time.monotonic()<deadline:
                    time.sleep(0.02)
                self.assertTrue(ready.exists())
                process.send_signal(signum)
                process.wait(timeout=5)
                time.sleep(1.1)
                self.assertFalse(marker.exists(), 'Cancelled subprocess continued changing files')
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()


class SoftwareTests(Fixture):
    def setUp(self):
        super().setUp()
        (self.repo/'home/.chezmoidata').mkdir()
        shutil.copy(ROOT/'home/.chezmoidata/packages.yaml', self.repo/'home/.chezmoidata/packages.yaml')
        (self.repo/'locks').mkdir()
        self.installer = self.root/'fake-installer.sh'
        self.installer.write_text('''#!/bin/bash
set -eu
while [ "$#" -gt 0 ]; do
  if [ "$1" = -p ]; then prefix=$2; shift; fi
  shift
done
mkdir -p "$prefix/bin"
printf '#!/bin/sh\\nexit 0\\n' > "$prefix/bin/conda"
chmod +x "$prefix/bin/conda"
echo installed >> "$TEST_ROOT/install-log"
''')
        sha = hashlib.sha256(self.installer.read_bytes()).hexdigest()
        platforms = {x:{'url':'https://example.invalid/installer.sh','sha256':sha}
                     for x in ('MacOSX-arm64','MacOSX-x86_64','Linux-aarch64','Linux-x86_64')}
        (self.repo/'locks/miniforge.json').write_text(json.dumps({'version':'test','platforms':platforms}))
        self.commit()

    def fake_download(self):
        self.mock('curl', 'while [ "$#" -gt 0 ]; do\n if [ "$1" = --output ]; then cp "$TEST_ROOT/fake-installer.sh" "$2"; exit 0; fi\n shift\ndone\nexit 1\n')

    def test_default_software_profile_plans_without_installing(self):
        self.software('miniforge')
        self.assertFalse((self.target/'opt/miniforge3').exists())
        self.assertFalse((self.root/'unexpected').exists())

    def test_software_core_profile_no_actions(self):
        self.software('packages', 'install', '--profile', 'core', '--yes', okay=False)
        self.software('miniforge', 'apply', '--profile', 'core', '--yes', okay=False)
        self.assertFalse((self.root/'unexpected').exists())

    def test_skills_allowed_on_core_and_read_only_on_dirty_tree(self):
        shutil.copy(ROOT/'home/.chezmoidata/skills.yaml', self.repo/'home/.chezmoidata/skills.yaml')
        self.commit()
        (self.repo/'home/dot_probe').write_text('dirty\n')
        self.software('skills', 'plan', '--profile', 'core')
        self.software('skills', 'audit', '--profile', 'core')
        self.software('miniforge', 'plan')
        self.assertIn('Dirty source', self.software('miniforge', 'apply', '--yes', okay=False).stderr)
        self.assertIn('Dirty source', self.software('skills', 'install', '--yes', okay=False).stderr)

    def test_default_python_does_not_write_source_bytecode(self):
        scripts = self.repo/'scripts'
        scripts.mkdir()
        for name in ('dotfiles', 'software'):
            shutil.copy(ROOT/'scripts'/name, scripts/name)
        shutil.copytree(ROOT/'scripts/dotfiles_lib', scripts/'dotfiles_lib',
                        ignore=shutil.ignore_patterns('__pycache__'))
        self.commit()
        env = dict(self.env)
        env.pop('PYTHONDONTWRITEBYTECODE', None)
        env.pop('PYTHONPYCACHEPREFIX', None)
        # Force the normal CPython location even on Apple's prefixed-cache build.
        code = "import sys,runpy;sys.pycache_prefix=None;sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')"
        self.cmd([sys.executable, '-c', code, scripts/'software', 'miniforge', 'plan',
                  '--profile', 'full', '--target', self.target], env=env)
        self.assertEqual(list(scripts.rglob('__pycache__')), [])
        self.assertEqual(self.git('status', '--porcelain=v1'), '')

    def test_brew_install_and_upgrade_separate(self):
        self.mock('brew', 'printf "%s %s %s\\n" "$*" "$HOMEBREW_NO_AUTO_UPDATE" "$HOMEBREW_NO_INSTALL_CLEANUP" >> "$TEST_ROOT/brew-log"\n')
        self.software('packages', 'plan', '--profile', 'full')
        self.assertFalse((self.root/'brew-log').exists())
        self.software('packages', 'install', '--profile', 'full', '--yes')
        log = (self.root/'brew-log').read_text()
        self.assertIn('--no-upgrade', log)
        self.assertNotIn('--upgrade', log)
        self.assertNotIn('update ', log)
        self.software('packages', 'upgrade', '--profile', 'full', '--yes')
        log = (self.root/'brew-log').read_text()
        self.assertIn('--upgrade', log)
        self.assertIn('update ', log)

    def test_brew_failure_stops_verification(self):
        self.mock('brew', 'echo "$*" >> "$TEST_ROOT/brew-log"\nexit 9\n')
        self.software('packages', 'upgrade', '--profile', 'full', '--yes', okay=False)
        self.assertEqual((self.root/'brew-log').read_text(), 'update\n')

    def test_apt_wrong_platform_rejected(self):
        with patch.object(SOFTWARE, 'package_data', return_value={'packages': {'darwin': {}}, 'osid':'darwin'}):
            args = types.SimpleNamespace(action='plan', manager='apt')
            with self.assertRaises(SOFTWARE.Stop):
                SOFTWARE.packages(args, ['Darwin','arm64'])

    def test_apt_permission_and_selected_upgrade_only(self):
        data = {'packages': {'linux': {'apt':['git','zsh']}}, 'osid':'linux-ubuntu', 'sudo':False}
        args = types.SimpleNamespace(action='upgrade', manager='apt', yes=True)
        with patch.object(SOFTWARE, 'package_data', return_value=data), \
             patch.object(SOFTWARE.shutil, 'which', return_value='/mock/apt-get'), \
             patch.object(SOFTWARE, 'run', return_value=b'') as command:
            with self.assertRaises(SOFTWARE.Stop):
                SOFTWARE.packages(args, ['Linux','aarch64'])
            command.assert_not_called()
            data['sudo'] = True
            SOFTWARE.packages(args, ['Linux','aarch64'])
            self.assertEqual(command.call_args_list[-1].args[0],
                ['sudo','-n','apt-get','install','-y','--only-upgrade','git','zsh'])
            self.assertEqual(command.call_args_list[0].args[0], ['sudo','-n','true'])

    def test_miniforge_network_failure_no_install(self):
        self.software('miniforge', 'apply', '--profile', 'full', '--yes', okay=False)
        self.assertFalse((self.target/'opt/miniforge3').exists())

    def test_miniforge_symlink_prefix_refused(self):
        (self.target/'opt').symlink_to(self.root, target_is_directory=True)
        self.software('miniforge','apply','--profile','full','--yes',okay=False)
        self.assertFalse((self.root/'unexpected').exists())

    def test_miniforge_hash_mismatch_no_install(self):
        self.fake_download()
        self.installer.write_text(self.installer.read_text()+'# changed\n')
        result = self.software('miniforge', 'apply', '--profile', 'full', '--yes', okay=False)
        self.assertIn('SHA-256 mismatch', result.stderr)
        self.assertFalse((self.root/'install-log').exists())

    def test_miniforge_repeat_and_explicit_existing_update(self):
        self.fake_download()
        self.software('miniforge', 'plan', '--profile', 'full')
        self.assertFalse((self.root/'install-log').exists())
        for _ in range(2):
            self.software('miniforge', 'apply', '--profile', 'full', '--yes')
        self.assertEqual((self.root/'install-log').read_text(), 'installed\n')
        self.software('miniforge', 'verify', '--profile', 'full')
        (self.target/'opt/miniforge3/.dotfiles-installer-sha256').unlink()
        self.software('miniforge', 'apply', '--profile', 'full', '--yes', okay=False)
        self.software('miniforge', 'apply', '--profile', 'full', '--yes', '--update-existing')
        self.assertEqual((self.root/'install-log').read_text().count('installed'), 2)


class TemplateTests(Fixture):
    def setUp(self):
        super().setUp()
        shutil.rmtree(self.repo/'home')
        shutil.copytree(ROOT/'home', self.repo/'home')
        self.commit()
        self.mock('brew', 'if [ "${1:-}" = --prefix ]; then echo /mock/brew; else exit 97; fi\n')

    def chezmoi(self, profile, skip_externals, command, *args, okay=True, extra=None):
        data = dict(profile=profile)
        if skip_externals:
            data['skip_externals'] = True
        if extra:
            data.update(extra)
        cmd = ['chezmoi', '--source', self.repo, '--destination', self.target,
               '--config', self.config, '--persistent-state', self.root/'state.boltdb',
               '--cache', self.root/'cache', '--override-data', json.dumps(data)]
        if skip_externals:
            cmd.append('--refresh-externals=never')
        return self.cmd(cmd + [command, *args], okay=okay)

    def test_missing_profile_defaults_full_without_managing_credentials(self):
        for company in (False, True):
            self.config.write_text(json.dumps({'data': {'ephemeral': False,
                'company': company, 'homebrew': True, 'sudo': False,
                'osid': 'darwin', 'email': '', 'skip_externals': True}}))
            result = self.cmd(['chezmoi', '--source', self.repo,
                '--destination', self.target, '--config', self.config,
                '--persistent-state', self.root/'state.boltdb',
                '--cache', self.root/'cache', '--refresh-externals=never',
                'dump', '--format=json'])
            contents = json.loads(result.stdout)
            self.assertIn('.vimrc', contents)
            self.assertIn('.tmux.conf', contents)
            for name in contents:
                self.assertFalse(name == '.ssh' or name.startswith('.ssh/'))
                self.assertFalse(name == '.aws' or name.startswith('.aws/'))
            self.assertNotIn('.oh-my-zsh', contents)
            self.assertFalse((self.root/'unexpected').exists())

    def test_core_and_full_isolation_and_shell_syntax(self):
        for profile in ('core','full'):
            contents = json.loads(self.chezmoi(profile, True, 'dump', '--format=json').stdout)
            self.assertNotIn('.tmux', contents)
            if profile == 'core':
                self.assertNotIn('.vimrc', contents)
                self.assertNotIn('.oh-my-zsh', contents)
                self.assertNotIn('conda shell.zsh hook', contents['.zshrc']['contents'])
            else:
                self.assertIn('.vimrc', contents)
                self.assertIn('.tmux.conf', contents)
            gitconfig = self.root/'rendered.gitconfig'
            gitconfig.write_text(contents['.config/git/config']['contents'])
            self.cmd(['git','config','--file',gitconfig,'--list'])
            self.assertNotIn('Lei Chen', gitconfig.read_text())
            self.assertNotIn('grok-phantom', gitconfig.read_text())
            for name, entry in contents.items():
                if name.endswith(('.zsh', '.zshrc', '.zprofile')) and entry['type'] == 'file':
                    output = self.root/'rendered.zsh'
                    output.write_text(entry['contents'])
                    self.cmd(['zsh','-n',output])

    def test_config_only_preserves_external_overlay_files(self):
        external = self.target/'.oh-my-zsh'
        external.mkdir()
        (external/'user-plugin.txt').write_text('keep me\n')
        self.apply('--profile', 'full', '--no-externals')
        self.assertEqual((external/'user-plugin.txt').read_text(), 'keep me\n')
        self.assertFalse((self.root/'unexpected').exists())

    def test_externals_rendered_only_for_full_without_skip(self):
        path = self.repo/'home/.chezmoiexternal.toml.tmpl'
        for profile, skip in [('core', True), ('full', True), ('core', False)]:
            output = self.chezmoi(profile, skip, 'execute-template', '--file', path).stdout
            self.assertEqual(output.strip(), '')
        output = self.chezmoi('full', False, 'execute-template', '--file', path).stdout
        self.assertEqual(output.count('checksum.sha256'), 20)
        self.assertNotIn('jedi-vim', output)
        self.assertNotIn('master', output)
        self.assertNotIn('latest', output)
        self.assertNotIn('168h', output)

    def test_yazi_plugins_gated_on_externals_or_installed_plugin(self):
        for source_name, plugin_name, needle in [
            ('yazi.toml.tmpl', 'md-glow.yazi', 'run = "md-glow"'),
            ('keymap.toml.tmpl', 'smart-enter.yazi', 'run  = "plugin smart-enter"'),
        ]:
            with self.subTest(config=source_name):
                template = self.repo/'home/private_dot_config/yazi'/source_name
                self.assertNotIn(needle, self.chezmoi('full', True, 'execute-template', '--file', template).stdout)
                self.assertIn(needle, self.chezmoi('full', False, 'execute-template', '--file', template).stdout)
                plugin = self.target/'.config/yazi/plugins'/plugin_name/'main.lua'
                plugin.parent.mkdir(parents=True, exist_ok=True)
                plugin.write_text('return {}\n')
                self.assertIn(needle, self.chezmoi('full', True, 'execute-template', '--file', template).stdout)

    def test_jedi_vim_removed_only_when_externals_managed(self):
        jedi = self.target/'.vim/bundle/jedi-vim'
        jedi.mkdir(parents=True)
        (jedi/'marker').write_text('old\n')
        remove_tmpl = self.repo/'home/.chezmoiremove.tmpl'
        self.assertNotIn('.vim/bundle/jedi-vim', self.chezmoi('full', True, 'execute-template', '--file', remove_tmpl).stdout)
        self.assertNotIn('.vim/bundle/jedi-vim', self.chezmoi('core', False, 'execute-template', '--file', remove_tmpl).stdout)
        self.assertIn('.vim/bundle/jedi-vim', self.chezmoi('full', False, 'execute-template', '--file', remove_tmpl).stdout)
        self.apply('--profile', 'full', '--no-externals')
        self.assertTrue((jedi/'marker').exists())

    def test_vim_config_uses_exepath_fzf_and_pathogen_guard(self):
        vim = self.chezmoi('full', True, 'execute-template', '--file',
                           self.repo/'home/private_dot_config/vim/my_configs.vim.tmpl').stdout
        self.assertIn("exepath('fzf')", vim)
        self.assertIn("autoload/pathogen.vim", vim)
        self.assertNotIn('/mock/brew', vim)

    def test_agent_skills_have_claude_links(self):
        home = self.repo/'home'
        skills = {p.name for p in (home/'dot_agents/skills').iterdir() if p.is_dir()}
        links = {p.name.removeprefix('symlink_'): p.read_text().strip()
                 for p in (home/'private_dot_claude/skills').iterdir()}
        manifest = (ROOT/'home/.chezmoidata/skills.yaml').read_text()
        codex_only = set(re.findall(r'^    - ([a-z0-9._-]+)$', manifest.split('codex_only:')[1].split('\n\n')[0], re.M))
        self.assertEqual(links, {n: '../../.agents/skills/'+n for n in skills - codex_only})

    def test_linux_template_platform_guards(self):
        extra = {'chezmoi': {'os':'linux','arch':'arm64','osRelease':{'id':'ubuntu'}}, 'osid':'linux-ubuntu'}
        contents = json.loads(self.chezmoi('full', True, 'dump', '--format=json', extra=extra).stdout)
        self.assertNotIn('.config/karabiner/karabiner.json', contents)
        self.assertFalse(any(x.startswith('Library/') for x in contents))
        external = self.chezmoi('full', False, 'execute-template', '--file',
            self.repo/'home/.chezmoiexternal.toml.tmpl', extra=extra).stdout
        self.assertIn('.local/share/fonts', external)
        self.assertNotIn('Library/Fonts', external)

    def test_external_checksum_failure_before_apply(self):
        asset = self.root/'external.txt'
        asset.write_text('actual bytes')
        manifest = self.repo/'home/.chezmoidata/external-lock.json'
        manifest.write_text(json.dumps({'external_lock':[{'target':'test.ttf','kind':'font',
            'url':asset.as_uri(), 'sha256':'0'*64}]}))
        self.commit()
        self.cli('apply', '--profile', 'full', okay=False)
        self.assertFalse((self.target/'Library/Fonts/test.ttf').exists())

    def test_external_archives_with_own_config_are_consistent(self):
        locked = []
        for number, (target, name) in enumerate([('.oh-my-zsh','oh-my-zsh.sh'),
                ('.oh-my-zsh/custom/plugins/test','plugin.zsh'), ('.vim_runtime','vimrcs/basic.vim')]):
            archive = self.root/f'archive-{number}.tar.gz'
            with tarfile.open(archive, 'w:gz') as stream:
                data = b'# harmless fixture\n'
                entry = tarfile.TarInfo('upstream/'+name)
                entry.size = len(data)
                stream.addfile(entry, io.BytesIO(data))
            locked.append(dict(target=target, kind='archive', url=archive.as_uri(),
                               sha256=hashlib.sha256(archive.read_bytes()).hexdigest()))
        (self.repo/'home/.chezmoidata/external-lock.json').write_text(json.dumps({'external_lock':locked}))
        self.commit()
        self.apply('--profile', 'full')
        self.cli('verify', '--profile', 'full')
        self.assertTrue((self.target/'.config/vim/my_configs.vim').is_file())
        self.assertTrue((self.target/'.config/zsh/completions/_chezmoi').is_file())
        self.assertTrue((self.target/'.oh-my-zsh/custom/plugins/test/plugin.zsh').is_file())
        self.apply('--profile', 'full')

    def test_ephemeral_fonts_and_unknown_os_are_guarded(self):
        template = self.repo/'home/.chezmoiexternal.toml.tmpl'
        for extra in ({'ephemeral':True}, {'chezmoi':{'os':'freebsd','arch':'amd64'}}):
            output = self.chezmoi('full', False, 'execute-template', '--file', template, extra=extra).stdout
            self.assertNotIn('.ttf', output)

    def test_init_blank_and_local_identity(self):
        path = self.repo/'home/.chezmoi.toml.tmpl'
        output = self.chezmoi('core', True, 'execute-template', '--init',
            '--promptBool','company=false,ephemeral=false,sudo=false',
            '--promptString','Git name (blank to configure locally)=',
            '--promptChoice','Configuration profile=core','--file',path).stdout
        self.assertIn('git_name = ""',output)
        self.assertNotIn('grok.phantom',output)
        output = self.chezmoi('core', True, 'execute-template', '--file',
            self.repo/'home/private_dot_config/git/config.tmpl',
            extra={'git_name':'Example User','email':'person@example.invalid'}).stdout
        self.assertIn('name = "Example User"',output)
        self.assertIn('email = "person@example.invalid"',output)
        self.assertNotIn('includeIf',output)

    def test_gui_proxy_agent_uses_the_shared_proxy_ports_and_quotes_ipv6(self):
        path = self.repo/'home/Library/private_LaunchAgents/local.dotfiles.gui-proxy.plist.tmpl'
        out = self.chezmoi('core', True, 'execute-template', '--file', path,
            extra={'chezmoi':{'os':'darwin'},'proxy_host':'[::1]','proxy_http_port':'6152','proxy_socks_port':'6153'}).stdout
        import plistlib
        data = plistlib.loads(out.encode())
        script = data['ProgramArguments'][2]
        self.assertIn("launchctl setenv HTTPS_PROXY 'http://[::1]:6152'", script)
        self.assertIn("launchctl setenv ALL_PROXY 'socks5://[::1]:6153'", script)
        self.assertEqual(data['Label'], 'local.dotfiles.gui-proxy')

    def test_proxyon_ssh_exports_no_proxy(self):
        out = self.chezmoi('core', True, 'execute-template', '--file',
            self.repo/'home/private_dot_config/zsh/conf.d/40-proxy.zsh.tmpl',
            extra={'proxy_host':'127.0.0.1','proxy_http_port':'18080','proxy_socks_port':'18081'}).stdout
        script = self.root/'proxy.zsh'
        script.write_text(out)
        result = self.cmd(['zsh', '-f', '-c', f'source {script}; proxyon-ssh; print -r -- "$no_proxy|$NO_PROXY"']).stdout.strip()
        self.assertIn('127.0.0.1', result)
        left, right = result.split('|', 1)
        self.assertEqual(left, right)

    def test_personal_signing_uses_the_1password_key_or_inline_key(self):
        key = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest lei-personal'
        extra = {'personal_email':'me@example.invalid','email':'work@example.invalid',
                 'personal_git_signing':True,'ssh_personal_pubkey':key,
                 'ssh_managed':True,'chezmoi':{'os':'darwin'}}
        git = self.repo/'home/private_dot_config/git'
        conf = self.chezmoi('core', True, 'execute-template', '--file', git/'personal.conf.tmpl', extra=extra).stdout
        for line in ('signingkey = ~/.ssh/personal-1password.pub','format = ssh','gpgsign = true','op-ssh-sign',
                     f'program = "{self.target}/bin/git-ssh-sign"'):
            self.assertIn(line, conf)
        unmanaged = self.chezmoi('core', True, 'execute-template', '--file', git/'personal.conf.tmpl',
                                 extra=dict(extra, ssh_managed=False)).stdout
        self.assertIn('signingkey = "key::ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest"', unmanaged)
        signers = self.chezmoi('core', True, 'execute-template', '--file', git/'allowed_signers.tmpl', extra=extra).stdout
        self.assertEqual(signers.strip(), 'me@example.invalid namespaces="git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest')
        # Personal verification key stays in allowed_signers on Linux too; signing config stays darwin-only.
        linux_signers = self.chezmoi('core', True, 'execute-template', '--file', git/'allowed_signers.tmpl',
                                     extra=dict(extra, chezmoi={'os':'linux'})).stdout
        self.assertEqual(linux_signers.strip(), 'me@example.invalid namespaces="git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest')
        # Malformed single-token pubkey fails cleanly instead of panicking slice().
        self.chezmoi('core', True, 'execute-template', '--file', git/'allowed_signers.tmpl',
                     extra=dict(extra, ssh_personal_pubkey='ssh-ed25519-only'), okay=False)
        self.chezmoi('core', True, 'execute-template', '--file', git/'personal.conf.tmpl',
                     extra=dict(extra, ssh_managed=False, ssh_personal_pubkey='ssh-ed25519-only'), okay=False)
        extra['automation_signing_pubkey'] = 'ssh-ed25519\tAAAAC3NzaC1lZDI1NTE5AAAAIauto auto-test'
        signers = self.chezmoi('core', True, 'execute-template', '--file', git/'allowed_signers.tmpl', extra=extra).stdout
        self.assertIn('me@example.invalid namespaces="git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIauto', signers)
        self.assertIn('work@example.invalid namespaces="git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIauto', signers)
        plain = self.chezmoi('core', True, 'execute-template', '--file', git/'personal.conf.tmpl',
            extra={'personal_email':'me@example.invalid'}).stdout
        self.assertNotIn('gpgsign', plain)

    def test_ssh_is_opt_in_and_personal_hosts_need_a_document(self):
        def managed(extra):
            out = self.chezmoi('core', True, 'managed', '--include', 'files', extra=extra).stdout.split()
            return [name for name in out if name.startswith('.ssh')]
        self.assertEqual(managed({}), [])
        self.assertEqual(sorted(managed({'ssh_managed':True})), ['.ssh/config', '.ssh/controlmasters/.keep'])
        self.assertIn('.ssh/personal-1password.pub', managed({'ssh_managed':True,'ssh_personal_pubkey':'ssh-ed25519 AAAA test'}))
        self.assertIn('.ssh/config.d/personal.conf',
            managed({'ssh_managed':True,'ssh_personal_document':'SSH hosts'}))

    def test_personal_hosts_from_a_local_fleet_checkout(self):
        def managed(extra):
            out = self.chezmoi('core', True, 'managed', '--include', 'files', extra=extra).stdout.split()
            return '.ssh/config.d/personal.conf' in out
        fleet = self.root/'infra'
        (fleet/'scripts').mkdir(parents=True)
        (fleet/'fleet.json').write_text('{}')
        wrapper = fleet/'scripts/fleet'
        wrapper.write_text('#!/bin/sh\n[ "$1" = "ssh" ] || exit 1\nprintf "Host demo\\n    HostName 192.0.2.7\\n"\n')
        wrapper.chmod(0o755)
        data = {'ssh_managed': True, 'ssh_personal_fleet': str(fleet), 'ssh_personal_document': 'SSH hosts'}
        self.assertTrue(managed(data))
        rendered = self.chezmoi('core', True, 'execute-template', '--file',
            self.repo/'home/private_dot_ssh/private_config.d/private_personal.conf.tmpl', extra=data).stdout
        self.assertIn(f'from fleet.json in {fleet}', rendered)
        self.assertIn('Host demo\n    HostName 192.0.2.7', rendered)
        self.assertNotIn('1Password', rendered)
        # Missing wrapper or fleet.json skips the file instead of falling back to 1Password.
        wrapper.unlink()
        self.assertFalse(managed(data))
        wrapper.write_text('#!/bin/sh\nexit 0\n')
        wrapper.chmod(0o755)
        (fleet/'fleet.json').unlink()
        self.assertFalse(managed(data))

    def test_ssh_config_orders_categories_before_defaults_and_parses(self):
        agent = 'IdentityAgent "~/Library/Group Containers/2BUA8C4S2C.com.1password/t/agent.sock"'
        path = self.repo/'home/private_dot_ssh/private_config.tmpl'
        categories = ['~/.ssh/config.d/git.conf', '~/.ssh/config.d/hosts.conf',
                      '~/.ssh/config.d/personal.conf', '~/.ssh/config.d/work.conf',
                      '~/.ssh/config.d/temp.conf', '~/.ssh/config.d/*.local.conf']
        for platform in ('darwin', 'linux'):
            with self.subTest(platform=platform):
                plain = self.chezmoi('core', True, 'execute-template', '--file', path,
                    extra={'ssh_managed':True,'chezmoi':{'os':platform}}).stdout
                self.assertNotIn('IdentityAgent', plain)
                includes = [line.split()[1] for line in plain.splitlines() if line.startswith('Include ')]
                self.assertEqual(includes, categories)
        self.assertLess(plain.index('work.conf'), plain.index('Host *'))
        with_agent = self.chezmoi('core', True, 'execute-template', '--file', path,
            extra={'ssh_managed':True,'ssh_1password_agent':True,'chezmoi':{'os':'darwin'}}).stdout
        self.assertNotIn("orbstack", with_agent)
        self.assertIn(agent, with_agent)
        self.assertIn('IdentitiesOnly yes', with_agent)
        self.assertLess(with_agent.index('Match host * exec'), with_agent.index('Host *'))
        self.assertNotIn('Match host', plain)
        # Rendered config parses, and a category file wins over the defaults.
        ssh = self.target/'.ssh'
        (ssh/'config.d').mkdir(parents=True)
        (ssh/'config').write_text(plain)
        (ssh/'config.d/work.conf').write_text('Host box\n    HostName 192.0.2.10\n    ForwardAgent yes\n')
        resolved = self.cmd(['ssh', '-G', '-F', ssh/'config', 'box']).stdout
        self.assertIn('hostname 192.0.2.10', resolved)
        self.assertIn('forwardagent yes', resolved)
        self.assertIn('serveraliveinterval 30', resolved)
        (ssh/'config.d/hosts.conf').write_text('Host box\n    ForwardAgent no\n')
        resolved = self.cmd(['ssh', '-G', '-F', ssh/'config', 'box']).stdout
        self.assertIn('forwardagent no', resolved)

    def test_personal_email_applies_only_under_personal_directory(self):
        extra={'email':'work@example.invalid','personal_email':'me@example.invalid'}
        config = self.chezmoi('core', True, 'execute-template', '--file',
            self.repo/'home/private_dot_config/git/config.tmpl', extra=extra).stdout
        self.assertIn('[includeIf "gitdir:~/workspace/personal/"]',config)
        self.assertIn('path = ~/.config/git/personal.conf',config)
        personal = self.chezmoi('core', True, 'execute-template', '--file',
            self.repo/'home/private_dot_config/git/personal.conf.tmpl', extra=extra).stdout
        self.assertIn('email = "me@example.invalid"',personal)
        empty = self.chezmoi('core', True, 'execute-template', '--file',
            self.repo/'home/private_dot_config/git/personal.conf.tmpl', extra={'email':'work@example.invalid'}).stdout
        self.assertEqual(empty.strip(),'')

    def test_automation_git_global_overrides_personal_signing_last(self):
        path = self.repo/'home/private_dot_config/git/config.tmpl'
        extra = {'personal_email':'me@example.invalid'}
        self.assertNotIn('automation-signing', self.chezmoi('core', True, 'execute-template', '--file', path,
            extra=extra).stdout)
        config = self.chezmoi('core', True, 'execute-template', '--file', path,
            extra=dict(extra, automation_git_global=True)).stdout
        self.assertLess(config.index('personal.conf'), config.index('automation-signing'))
        self.assertIn(f'signingkey = "{self.target}/.ssh/automation-signing"', config)
        gitconfig = self.root/'automation.gitconfig'
        gitconfig.write_text(config)
        def get(key):
            return self.cmd(['git', 'config', '--file', gitconfig, '--get-all', key]).stdout.split('\n')[:-1]
        self.assertEqual(get('url.https://github.com/.insteadof'), ['git@github.com:', 'ssh://git@github.com/'])
        self.assertEqual(get('credential.https://github.com.helper')[0], '')
        self.assertTrue(get('credential.https://github.com.helper')[1].endswith('auth git-credential'))
        self.assertEqual(get('gpg.ssh.program'), ['ssh-keygen'])


if __name__ == '__main__':
    unittest.main()
