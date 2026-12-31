"""Agent skills from home/.chezmoidata/skills.yaml: install, update, verify and audit (Python 3.9+).

Codex reads ~/.agents/skills. Local skills come from chezmoi, upstream ones
from the official `skills` installer, which records them in ~/.agents/.skill-lock.json.
"""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from .common import Stop, capture, run

NAME = re.compile(r'[a-z0-9][a-z0-9._-]*')
REPO = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9._-]+')


def load(args):
    raw = capture(['chezmoi', '--source', args.repo, '--destination', args.target, '--config', args.config,
                   '--no-tty', 'execute-template',
                   '{{ dict "skills" .skills "skills_kept" (get . "skills_kept") | toJson }}'],
                  stage='skills configuration')
    payload = json.loads(raw)
    manifest = payload['skills']
    if not isinstance(manifest, dict):
        raise Stop('skills data must be a mapping')
    local_kept = payload.get('skills_kept')
    if local_kept not in (None, ''):
        if not isinstance(local_kept, list) or any(not isinstance(n, str) or not NAME.fullmatch(n) for n in local_kept):
            raise Stop('skills_kept must be a list of skill names')
        manifest['kept'] = list(dict.fromkeys(list(manifest.get('kept', [])) + local_kept))
    return validate(manifest)


def validate(manifest):
    if not isinstance(manifest, dict):
        raise Stop('skills data must be a mapping')
    if not re.fullmatch(r'skills@\d+\.\d+\.\d+', str(manifest.get('cli', ''))):
        raise Stop('skills.cli must pin the installer as skills@X.Y.Z')
    for key in ('local', 'external', 'kept', 'retired'):
        names = manifest.setdefault(key, [])
        if not isinstance(names, list) or any(not isinstance(n, str) or not NAME.fullmatch(n) for n in names):
            raise Stop(f'skills.{key} must be a list of skill names')
    upstream = manifest.setdefault('upstream', [])
    for entry in upstream:
        if not isinstance(entry, dict) or not REPO.fullmatch(str(entry.get('repo', ''))):
            raise Stop('each skills.upstream entry needs repo: owner/name')
        names = entry.get('skills')
        if not isinstance(names, list) or not names or any(n != '*' and not NAME.fullmatch(str(n)) for n in names):
            raise Stop(f"{entry['repo']}: skills must list names, or ['*']")
        if entry.get('os') not in (None, 'darwin', 'linux'):
            raise Stop(f"{entry['repo']}: os must be darwin or linux")
        if entry.get('requires') is not None and not NAME.fullmatch(str(entry['requires'])):
            raise Stop(f"{entry['repo']}: requires must be a command name")
    named = [n for key in ('local', 'external', 'kept', 'retired') for n in manifest[key]]
    named += [n for e in upstream for n in e['skills'] if n != '*']
    repeated = sorted(n for n, count in Counter(named).items() if count > 1)
    if repeated:
        raise Stop('skill listed more than once: ' + ', '.join(repeated))
    return manifest


class Home:
    def __init__(self, target):
        self.target = target
        self.agents = target/'.agents/skills'
        self.lock_file = target/'.agents/.skill-lock.json'

    @staticmethod
    def names(directory):
        if not directory.is_dir():
            return set()
        return {p.name for p in directory.iterdir()
                if not p.name.startswith('.') and (p.is_symlink() or p.is_dir())}

    def lock(self):
        """Skill name -> lowercase owner/repo, as the official installer recorded it."""
        try:
            entries = json.loads(self.lock_file.read_text()).get('skills', {})
        except (OSError, ValueError):
            return {}
        sources = {}
        for name, entry in entries.items():
            source = str(entry.get('source') or entry.get('sourceUrl') or '').lower()
            sources[name] = re.sub(r'^https://github\.com/|\.git$|/$', '', source)
        return sources


class BackupDir:
    """Create a collision-free backup directory only when a real directory is moved."""
    def __init__(self, home):
        self.base = home.target/'.local/state/dotfiles/skills-backup'
        self.path = None

    def ensure(self):
        if self.path is None:
            self.base.mkdir(parents=True, exist_ok=True)
            self.path = Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'), dir=self.base))
        return self.path


def applies(entry, system):
    if entry.get('os') and entry['os'] != system:
        return False
    return not entry.get('requires') or shutil.which(entry['requires']) is not None


def expected(manifest, system):
    """Upstream entries for this host, and the explicit skill names they provide."""
    entries = [e for e in manifest['upstream'] if applies(e, system)]
    return entries, {n for e in entries for n in e['skills'] if n != '*'}


def _tree_files(root):
    return {
        p.relative_to(root).as_posix(): p
        for p in root.rglob('*')
        if p.is_file() and not any(part.startswith('.') or part == '__pycache__'
                                   for part in p.relative_to(root).parts)
    }


def _local_drifted(source_dir, target_dir):
    source_files = _tree_files(source_dir)
    target_files = _tree_files(target_dir)
    if set(source_files) != set(target_files):
        return True
    return any(source_files[rel].read_bytes() != target_files[rel].read_bytes() for rel in source_files)


def findings(manifest, home, system, source=None):
    """Problems verify fails on: missing, drifted, or retired skills and broken links."""
    entries, names = expected(manifest, system)
    agents, lock = home.names(home.agents), home.lock()
    local_set = set(manifest['local'])
    found = []
    for name in sorted(local_set | names):
        target_dir = home.agents/name
        if not (target_dir/'SKILL.md').is_file():
            found.append(('missing', name, 'not in ~/.agents/skills'))
        elif name in local_set and source is not None and (source/name).is_dir():
            if _local_drifted(source/name, target_dir):
                found.append(('drifted', name, 'differs from home/dot_agents/skills; run chezmoi apply'))
    for entry in entries:
        if '*' in entry['skills'] and entry['repo'].lower() not in lock.values():
            found.append(('missing', entry['repo'], 'no skill installed from it'))
    for name in manifest['retired']:
        if name in agents:
            found.append(('retired', name, 'still in ~/.agents'))
    for name in sorted(agents):
        path = home.agents/name
        if path.is_symlink() and not path.exists():
            found.append(('broken-link', name, str(path).replace(str(home.target), '~')))
    return found


def unmanaged(manifest, home, system):
    """Installed skills that the manifest does not account for."""
    sources = {e['repo'].lower() for e in manifest['upstream']}
    known = set(manifest['local']) | set(manifest['external']) | set(manifest['kept'])
    known |= set(manifest['retired'])
    known |= {n for e in manifest['upstream'] for n in e['skills'] if n != '*'}
    lock = home.lock()
    installed = home.names(home.agents)
    return sorted(n for n in installed if n not in known and lock.get(n) not in sources)


def installer(manifest, args):
    npx = shutil.which('npx')
    if not npx:
        raise Stop('npx (Node.js) is required for upstream skills')
    env = dict(os.environ, HOME=str(args.target))
    return [npx, '-y', manifest['cli']], env


def move_aside(path, backup, label, dry_run):
    """Unlink a symlink; move a real directory into the backup, so nothing is deleted outright."""
    if path.is_symlink():
        print(f'  unlink {label}')
        if not dry_run:
            path.unlink()
    elif path.exists():
        print(f'  back up {label}')
        if not dry_run:
            destination = backup.ensure()/label.replace('~/', '').replace('/', '_')
            shutil.move(str(path), str(destination))


def installed(entry, home, lock):
    """Already installed from this repo: every named skill present, or any skill for ['*']."""
    source = entry['repo'].lower()
    if '*' in entry['skills']:
        return source in lock.values()
    return all(lock.get(n) == source and (home.agents/n/'SKILL.md').is_file() for n in entry['skills'])


def plan_changes(manifest, home, system, dry_run):
    """Move retired skills and copies that would shadow upstream installs."""
    backup = BackupDir(home)
    entries, _ = expected(manifest, system)
    lock = home.lock()
    for name in manifest['retired']:
        move_aside(home.agents/name, backup, f'~/.agents/skills/{name}', dry_run)
    for entry in entries:
        for name in entry['skills']:
            if name != '*' and lock.get(name) != entry['repo'].lower():
                # A repo-managed or copied version would shadow the upstream install.
                move_aside(home.agents/name, backup, f'~/.agents/skills/{name}', dry_run)
    return entries, backup


def add_skills(manifest, args, repo, names):
    # The global update command auto-detects agents and can recreate unwanted links.
    command, env = installer(manifest, args)
    run(command + ['add', repo, '-g', '-y', '-s', *names, '-a', 'codex'], env=env,
        stage='skills add ' + repo)


def run_skills(args, machine):
    if args.action not in ('plan', 'install', 'upgrade', 'verify', 'audit'):
        raise Stop('Skills support plan, install, upgrade, verify, audit')
    manifest = load(args)
    system = 'darwin' if machine[0] == 'Darwin' else 'linux'
    home = Home(args.target)
    source = Path(args.repo)/'home/dot_agents/skills'
    if args.action in ('verify', 'audit'):
        problems = findings(manifest, home, system, source=source)
        for kind, name, detail in problems:
            print(f'{kind}: {name}: {detail}')
        if args.action == 'audit':
            extra = unmanaged(manifest, home, system)
            if extra:
                print('unmanaged (add to skills.yaml or local skills_kept, or retire): ' + ', '.join(extra))
            print(f'{len(problems)} problem(s), {len(extra)} unmanaged.')
            return
        if problems:
            raise Stop(f'{len(problems)} skill problem(s); run install, or audit for detail')
        print('Skills match skills.yaml.')
        return
    if args.action == 'upgrade':
        lock = home.lock()
        entries, _ = expected(manifest, system)
        for entry in entries:
            repo = entry['repo']
            names = sorted(name for name, source in lock.items()
                           if source == repo.lower() and NAME.fullmatch(name)
                           and ('*' in entry['skills'] or name in entry['skills'])
                           and (home.agents/name/'SKILL.md').is_file())
            if names:
                add_skills(manifest, args, repo, names)
        print('Upstream skills updated; local skills change only through this repository.')
        return
    dry_run = args.action == 'plan'
    print('Cleanup:' if not dry_run else 'Cleanup (plan):')
    entries, backup = plan_changes(manifest, home, system, dry_run)
    lock = home.lock()
    for entry in entries:
        selected = entry['skills']
        if installed(entry, home, lock):
            continue
        print(f"  add {entry['repo']}: {' '.join(selected)}")
        if dry_run:
            continue
        add_skills(manifest, args, entry['repo'], selected)
    if dry_run:
        print('Plan only. Moved copies go to ~/.local/state/dotfiles/skills-backup/<time>/.')
        return
    if backup.path is not None:
        print('Backups: ' + str(backup.path).replace(str(home.target), '~'))
    problems = findings(manifest, home, system, source=source)
    if problems:
        for kind, name, detail in problems:
            print(f'{kind}: {name}: {detail}')
        raise Stop(f'{len(problems)} skill problem(s) remain after install')
    print('Skills installed and verified.')
