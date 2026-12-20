"""Offline test entry point. Never installs tools or applies to the caller's home."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
SUITES = ('unit', 'static', 'cached-externals', 'runtime')


def git(*args):
    return subprocess.check_output(
        ['git', '--no-optional-locks', '-C', str(ROOT), *args], text=True).strip()


def run_step(command, env, timeout=300):
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout, check=False)
        return result.returncode, result.stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, f'FAIL: {error}\n'


def shell_for(path):
    name = path.name.removesuffix('.tmpl')
    if (name.endswith('.zsh') or name in ('dot_zshrc', 'dot_zprofile', 'dot_zshenv', 'dot_zlogin', 'dot_zlogout')
            or (path.parent.parts[-2:] == ('zsh', 'completions') and name.startswith('_'))):
        return 'zsh'
    match = re.search(r'^#!([^\n]+)', path.read_text(errors='replace'),
                      re.MULTILINE if path.suffix == '.tmpl' else 0)
    if match:
        words = shlex.split(match[1])
        interpreter = Path(words[0]).name
        if interpreter == 'env' and len(words) > 1:
            interpreter = words[2] if words[1] == '-S' and len(words) > 2 else words[1]
        if interpreter in ('sh', 'bash', 'zsh'):
            return interpreter
    return None


def check_shell_files(root, names, env):
    shells = [(name, shell_for(root/name)) for name in names]
    shells = [(name, shell) for name, shell in shells if shell]
    checks = 0

    def checked(command, label, environment, content=None):
        result = subprocess.run(command, cwd=root, env=environment, input=content,
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise RuntimeError(f'{label}: {result.stdout}{result.stderr}')
        return result.stdout

    with tempfile.TemporaryDirectory(prefix='dotfiles-shell-') as directory:
        temp = Path(directory)
        isolated = dict(env, HOME=str(temp/'home'), XDG_CONFIG_HOME=str(temp/'config'),
                        XDG_CACHE_HOME=str(temp/'cache'), XDG_DATA_HOME=str(temp/'data'),
                        XDG_STATE_HOME=str(temp/'state'))
        for variable in ('BASH_ENV', 'ENV', 'ZDOTDIR'):
            isolated.pop(variable, None)
        (temp/'home').mkdir()
        config = temp/'config.json'
        config.write_text('{}')
        chezmoi = ['chezmoi', '--source', str(root), '--destination', isolated['HOME'],
                   '--config', str(config), '--persistent-state', str(temp/'state.boltdb'),
                   '--cache', isolated['XDG_CACHE_HOME'], '--refresh-externals=never', '--no-tty']
        for name, shell in shells:
            command = [shell, '-f', '-n'] if shell == 'zsh' else [shell, '-n']
            if name.endswith('.tmpl'):
                for system in ('darwin', 'linux'):
                    for profile in ('core', 'full'):
                        data = dict(chezmoi={'os': system}, osid=system, profile=profile,
                                    company=profile == 'full', ephemeral=profile == 'core',
                                    homebrew=system == 'darwin', sudo=False,
                                    email='', proxy_host='127.0.0.1', proxy_http_port='18080',
                                    proxy_socks_port='18081')
                        label = f'{name} ({system}/{profile})'
                        content = checked(chezmoi + ['--override-data', json.dumps(data),
                                          'execute-template', '--file', str(root/name)], label, isolated)
                        checked(command, label, isolated, content)
                        checks += 1
            else:
                checked(command, name, isolated, (root/name).read_text())
                checks += 1
    return len(shells), checks


def static_checks(env):
    files = git('ls-files', '-z').split('\0')
    files += git('ls-files', '--others', '--exclude-standard', '-z').split('\0')
    files = sorted(name for name in set(filter(None, files)) if (ROOT/name).is_file())
    count = 0
    for name in files:
        path = ROOT / name
        if path.suffix == '.py' or name in ('scripts/dotfiles', 'scripts/software', 'scripts/check-linux'):
            ast.parse(path.read_text(), filename=name)
            count += 1
        elif path.suffix == '.json' and not path.name.startswith('modify_'):
            json.loads(path.read_text())
            count += 1
        elif path.suffix == '.toml' and not path.name.startswith('modify_'):
            tomllib.loads(path.read_text())
            count += 1
    shells, checks = check_shell_files(ROOT, files, env)
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, env=env, check=True, capture_output=True)
    lock = json.loads((ROOT/'home/.chezmoidata/external-lock.json').read_text())
    assert len(lock['external_lock']) == 20, 'Review the expected resource count when changing the lock'
    for entry in lock['external_lock']:
        assert re.fullmatch(r'[0-9a-f]{64}', entry['sha256'])
        assert entry['url'].startswith('https://')
    return (f'parsed {count} Python/JSON/TOML files; {shells} shell files, {checks} syntax checks '
            '(templates: darwin/linux x core/full); diff whitespace and 20 lock entries checked.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', nargs='?', default='all', choices=(*SUITES, 'all'))
    parser.add_argument('--cache', type=Path, help='Previously downloaded upstream archives; never downloaded here')
    args = parser.parse_args()
    selected = ('unit', 'static') if args.suite == 'all' else (args.suite,)
    statuses = set()
    with tempfile.TemporaryDirectory(prefix='dotfiles-test-run-') as directory:
        temp = Path(directory)
        env = dict(PATH=os.environ.get('PATH', os.defpath), LANG='en_US.UTF-8',
                   PYTHONNOUSERSITE='1', HOME=str(temp/'home'), XDG_CONFIG_HOME=str(temp/'config'),
                   XDG_CACHE_HOME=str(temp/'cache'), XDG_DATA_HOME=str(temp/'data'),
                   XDG_STATE_HOME=str(temp/'state'), TMPDIR=str(temp/'tmp'),
                   GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1',
                   GIT_TERMINAL_PROMPT='0', PYTHONDONTWRITEBYTECODE='1',
                   NO_PROXY='127.0.0.1,localhost,::1')
        for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'XDG_STATE_HOME', 'TMPDIR'):
            Path(env[key]).mkdir(mode=0o700)
        missing = [tool for tool in ('git', 'chezmoi', 'zsh', 'bash') if not shutil.which(tool, path=env['PATH'])]
        for name in selected:
            if missing or (name != 'static' and os.geteuid() == 0):
                reason = ', '.join(missing) or 'root is unsupported'
                print(f'{name}: blocked ({reason})')
                statuses.add('blocked')
                continue
            if name == 'static':
                try:
                    detail = static_checks(env)
                    print(f'static: passed ({detail})')
                    statuses.add('passed')
                except (AssertionError, OSError, ValueError, SyntaxError, RuntimeError,
                        subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                    print(f'static: failed ({type(error).__name__}: {error})')
                    statuses.add('failed')
            elif name == 'unit':
                code, output = run_step([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], env)
                match = re.search(r'Ran (\d+) tests?', output)
                count = f' ({match.group(1)} tests)' if match else ''
                if code:
                    sys.stdout.write(output)
                    print(f'unit: failed{count}')
                    statuses.add('failed')
                else:
                    print(f'unit: passed{count}')
                    statuses.add('passed')
            else:
                if not args.cache or not args.cache.is_dir():
                    print(f'{name}: blocked (provide --cache with the 20 locked resources)')
                    statuses.add('blocked')
                    continue
                locked = json.loads((ROOT/'home/.chezmoidata/external-lock.json').read_text())['external_lock']
                expected = [item['target'] if item['kind'] == 'font' else item['repo'].replace('/', '_')+'.tar.gz' for item in locked]
                absent = sorted(set(item for item in expected if not (args.cache/item).is_file()))
                if absent:
                    print(f"{name}: blocked (missing from cache: {', '.join(absent)})")
                    statuses.add('blocked')
                    continue
                command = [sys.executable, '-B', 'tests/check_cached_externals.py', '--cache', str(args.cache.resolve())]
                if name == 'runtime':
                    command.append('--runtime')
                code, output = run_step(command, env)
                status = 'passed' if code == 0 else 'blocked' if code == 2 else 'failed'
                if status != 'passed':
                    sys.stdout.write(output)
                print(f'{name}: {status}')
                statuses.add(status)
    return 1 if 'failed' in statuses else 2 if 'blocked' in statuses else 0


if __name__ == '__main__':
    sys.exit(main())
