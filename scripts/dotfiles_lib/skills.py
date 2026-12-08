"""Agent skills from home/.chezmoidata/skills.yaml: install, update, verify and audit (Python 3.9+).

Skills live in ~/.agents/skills (read by Codex); Claude Code sees the ones linked from
~/.claude/skills. Local skills come from this repository through chezmoi, upstream ones
from the official `skills` installer, which records them in ~/.agents/.skill-lock.json.
"""
import itertools
import json
import math
import os
from pathlib import Path
import re
import shutil
import time
from collections import Counter

from .common import Stop, run

NAME = re.compile(r'[a-z0-9][a-z0-9._-]*')
REPO = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9._-]+')
AGENTS = ['codex', 'claude-code']
# Similar descriptions inside one upstream family (lark-*, asc-*) are expected, not overlap.
FAMILY = re.compile(r'^(asc|lark|meegle|obsidian|orca)-')
SIMILAR = 0.25
# Claude Code keeps skills synced from the user's account here; they are not ours to manage.
NOT_SKILLS = {'synced'}


def load(args):
    data = run(['chezmoi', '--source', args.repo, '--destination', args.target, '--config', args.config,
                '--no-tty', 'execute-template', '{{ .skills | toJson }}'], stage='skills configuration')
    return validate(json.loads(data))


def validate(manifest):
    if not isinstance(manifest, dict):
        raise Stop('skills data must be a mapping')
    if not re.fullmatch(r'skills@\d+\.\d+\.\d+', str(manifest.get('cli', ''))):
        raise Stop('skills.cli must pin the installer as skills@X.Y.Z')
    for key in ('local', 'external', 'kept', 'codex_only', 'retired'):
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
    # codex_only may repeat a local name: it only says where the skill is linked.
    named = [n for key in ('local', 'external', 'kept', 'retired') for n in manifest[key]]
    named += [n for n in manifest['codex_only'] if n not in manifest['local']]
    named += [n for e in upstream for n in e['skills'] if n != '*']
    repeated = sorted(n for n, count in Counter(named).items() if count > 1)
    if repeated:
        raise Stop('skill listed more than once: ' + ', '.join(repeated))
    return manifest


class Home:
    def __init__(self, target):
        self.target = target
        self.agents = target/'.agents/skills'
        self.claude = target/'.claude/skills'
        self.lock_file = target/'.agents/.skill-lock.json'

    @staticmethod
    def names(directory):
        if not directory.is_dir():
            return set()
        return {p.name for p in directory.iterdir()
                if not p.name.startswith('.') and p.name not in NOT_SKILLS and (p.is_symlink() or p.is_dir())}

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


def applies(entry, system):
    if entry.get('os') and entry['os'] != system:
        return False
    return not entry.get('requires') or shutil.which(entry['requires']) is not None


def expected(manifest, system):
    """Upstream entries for this host, and the explicit skill names they provide."""
    entries = [e for e in manifest['upstream'] if applies(e, system)]
    return entries, {n for e in entries for n in e['skills'] if n != '*'}


def findings(manifest, home, system):
    """Problems verify fails on: missing, retired or Claude-linked Codex-only skills, broken links."""
    entries, names = expected(manifest, system)
    agents, claude, lock = home.names(home.agents), home.names(home.claude), home.lock()
    found = []
    for name in sorted(set(manifest['local']) | names):
        if not (home.agents/name/'SKILL.md').is_file():
            found.append(('missing', name, 'not in ~/.agents/skills'))
        elif name not in claude and name not in manifest['codex_only']:
            found.append(('missing', name, 'not linked into ~/.claude/skills'))
    for entry in entries:
        if '*' in entry['skills'] and entry['repo'].lower() not in lock.values():
            found.append(('missing', entry['repo'], 'no skill installed from it'))
    for name in manifest['retired']:
        where = [label for label, present in (('~/.agents', name in agents), ('~/.claude', name in claude)) if present]
        if where:
            found.append(('retired', name, 'still in ' + ' and '.join(where)))
    for name in manifest['codex_only']:
        if name in claude:
            found.append(('codex-only', name, 'linked into ~/.claude/skills'))
    for directory in (home.agents, home.claude):
        for name in sorted(home.names(directory)):
            if (directory/name).is_symlink() and not (directory/name).exists():
                found.append(('broken-link', name, str(directory/name).replace(str(home.target), '~')))
    return found


def unmanaged(manifest, home, system):
    """Installed skills that the manifest does not account for."""
    entries, names = expected(manifest, system)
    sources = {e['repo'].lower() for e in manifest['upstream']}
    known = set(manifest['local']) | set(manifest['external']) | set(manifest['kept'])
    known |= set(manifest['codex_only']) | set(manifest['retired'])
    known |= {n for e in manifest['upstream'] for n in e['skills'] if n != '*'}
    lock = home.lock()
    installed = home.names(home.agents) | home.names(home.claude)
    return sorted(n for n in installed if n not in known and lock.get(n) not in sources)


def descriptions(home):
    found = {}
    for name in sorted(home.names(home.agents) | home.names(home.claude)):
        for directory in (home.agents, home.claude):
            path = directory/name/'SKILL.md'
            if path.is_file():
                text = path.read_text(errors='replace')[:4000]
                match = re.search(r'^description:\s*(.*?)(?=^[\w-]+:|^---)', text, re.M | re.S)
                found[name] = match.group(1) if match else ''
                break
    return found


def similar(home, threshold=SIMILAR):
    """Pairs whose descriptions overlap most (TF-IDF cosine); a hint for review, not a verdict."""
    stop = set('the a an and or of to for in on with use when this that is are be by from as it '
               'user skill skills only not do any its into via your'.split())
    words = {n: Counter(w for w in re.findall(r'[a-z][a-z0-9+-]{2,}|[一-鿿]{2,}', d.lower()) if w not in stop)
             for n, d in descriptions(home).items()}
    if len(words) < 2:
        return []
    frequency = Counter(w for counts in words.values() for w in counts)
    vectors = {n: {w: c*math.log(len(words)/frequency[w]) for w, c in counts.items()} for n, counts in words.items()}

    def cosine(a, b):
        dot = sum(v*b.get(w, 0) for w, v in a.items())
        norm = math.sqrt(sum(v*v for v in a.values())) * math.sqrt(sum(v*v for v in b.values()))
        return dot/norm if norm else 0

    pairs = []
    for a, b in itertools.combinations(sorted(vectors), 2):
        family = FAMILY.match(a)
        if family and b.startswith(family.group(1) + '-'):
            continue
        score = cosine(vectors[a], vectors[b])
        if score >= threshold:
            pairs.append((round(score, 2), a, b))
    return sorted(pairs, reverse=True)


def installer(manifest, args):
    npx = shutil.which('npx')
    if not npx:
        raise Stop('npx (Node.js) is required for upstream skills')
    env = dict(os.environ, HOME=str(args.target))
    return [npx, '-y', manifest['cli']], env


def backup_root(home):
    return home.target/'.local/state/dotfiles/skills-backup'/time.strftime('%Y%m%d-%H%M%S')


def move_aside(path, root, label, dry_run):
    """Unlink a symlink; move a real directory into the backup, so nothing is deleted outright."""
    if path.is_symlink():
        print(f'  unlink {label}')
        if not dry_run:
            path.unlink()
    elif path.exists():
        print(f'  back up {label}')
        if not dry_run:
            destination = root/label.replace('~/', '').replace('/', '_')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(destination))


def installed(entry, home, lock):
    """Already installed from this repo: every named skill present, or any skill for ['*']."""
    source = entry['repo'].lower()
    if '*' in entry['skills']:
        return source in lock.values()
    return all(lock.get(n) == source and (home.agents/n/'SKILL.md').is_file() for n in entry['skills'])


def plan_changes(manifest, home, system, dry_run):
    """Retired and Codex-only cleanup, plus clearing hand-made copies the installer would collide with."""
    root = backup_root(home)
    entries, names = expected(manifest, system)
    lock = home.lock()
    for name in manifest['retired']:
        move_aside(home.claude/name, root, f'~/.claude/skills/{name}', dry_run)
        move_aside(home.agents/name, root, f'~/.agents/skills/{name}', dry_run)
    for name in manifest['codex_only']:
        move_aside(home.claude/name, root, f'~/.claude/skills/{name}', dry_run)
    for entry in entries:
        for name in entry['skills']:
            if name != '*' and lock.get(name) != entry['repo'].lower():
                # A repo-managed or copied version would shadow the upstream install.
                move_aside(home.claude/name, root, f'~/.claude/skills/{name}', dry_run)
                move_aside(home.agents/name, root, f'~/.agents/skills/{name}', dry_run)
    return entries, root


def run_skills(args, machine):
    if args.action not in ('plan', 'install', 'upgrade', 'verify', 'audit'):
        raise Stop('Skills support plan, install, upgrade, verify, audit')
    manifest = load(args)
    system = 'darwin' if machine[0] == 'Darwin' else 'linux'
    home = Home(args.target)
    if args.action in ('verify', 'audit'):
        problems = findings(manifest, home, system)
        for kind, name, detail in problems:
            print(f'{kind}: {name}: {detail}')
        if args.action == 'audit':
            extra = unmanaged(manifest, home, system)
            if extra:
                print('unmanaged (add to skills.yaml or retire): ' + ', '.join(extra))
            for score, a, b in similar(home):
                print(f'similar {score:.2f}: {a} <-> {b}')
            print(f'{len(problems)} problem(s), {len(extra)} unmanaged; similar pairs are hints for review.')
            return
        if problems:
            raise Stop(f'{len(problems)} skill problem(s); run install, or audit for detail')
        print('Skills match skills.yaml.')
        return
    if args.action == 'upgrade':
        if not args.yes:
            raise Stop('Skills upgrade requires --yes')
        command, env = installer(manifest, args)
        print('Updating upstream skills...', flush=True)
        run(command + ['update', '-g', '-y'], env=env, stage='skills update', diagnostic_output=True)
        print('Upstream skills updated; local skills change only through this repository.')
        return
    dry_run = args.action == 'plan' or not args.yes
    if args.action == 'install' and not args.yes:
        raise Stop('Skills install requires --yes')
    print('Cleanup:' if not dry_run else 'Cleanup (plan):')
    entries, root = plan_changes(manifest, home, system, dry_run)
    lock = home.lock()
    for entry in entries:
        selected = entry['skills']
        if installed(entry, home, lock):
            continue
        print(f"  add {entry['repo']}: {' '.join(selected)}")
        if dry_run:
            continue
        command, env = installer(manifest, args)
        run(command + ['add', entry['repo'], '-g', '-y', '-s', *selected, '-a', *AGENTS], env=env,
            stage='skills add ' + entry['repo'], diagnostic_output=True)
    if dry_run:
        print('Plan only. Moved copies go to ~/.local/state/dotfiles/skills-backup/<time>/.')
        return
    if root.exists():
        print('Backups: ' + str(root).replace(str(home.target), '~'))
    problems = findings(manifest, home, system)
    if problems:
        for kind, name, detail in problems:
            print(f'{kind}: {name}: {detail}')
        raise Stop(f'{len(problems)} skill problem(s) remain after install')
    print('Skills installed and verified.')
