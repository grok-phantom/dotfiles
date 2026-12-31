"""scripts/software skills against temporary homes; the installer is mocked, no network."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from dotfiles_lib import skills  # noqa: E402
from dotfiles_lib.common import Stop  # noqa: E402


def manifest(**extra):
    data = {'cli': 'skills@1.10.1', 'local': ['own'], 'external': ['tool-skill', 'docx'], 'kept': ['by-hand'],
            'retired': ['old'], 'upstream': [{'repo': 'Owner/One', 'skills': ['up']},
                                             {'repo': 'Owner/Many', 'skills': ['*'], 'requires': 'sh'},
                                             {'repo': 'Owner/Mac', 'skills': ['mac-only'], 'os': 'darwin'}]}
    data.update(extra)
    return skills.validate(data)


class SkillsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='skills-test-')
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name)
        self.home = skills.Home(self.target)
        self.home.agents.mkdir(parents=True)

    def skill(self, name, description='does a thing'):
        directory = self.home.agents/name
        directory.mkdir()
        (directory/'SKILL.md').write_text(f'---\nname: {name}\ndescription: {description}\n---\nbody\n')

    def lock(self, **sources):
        self.home.lock_file.write_text(json.dumps({'version': 3, 'skills': {n: {'source': s} for n, s in sources.items()}}))

    def test_repository_manifest_renders_and_validates(self):
        config = self.target/'chezmoi.json'
        config.write_text('{}')
        rendered = subprocess.run(['chezmoi', '--config', config, '--source', ROOT/'home', 'execute-template',
                                   '{{ .skills | toJson }}'], capture_output=True, text=True, check=True,
                                  env=dict(os.environ, HOME=str(self.target))).stdout
        data = skills.validate(json.loads(rendered))
        local_dirs = sorted(p for p in (ROOT/'home/dot_agents/skills').iterdir() if p.is_dir())
        self.assertEqual(sorted(data['local']), [p.name for p in local_dirs])
        for p in local_dirs:
            self.assertRegex((p/'SKILL.md').read_text(), rf'(?m)^name:\s*{p.name}\s*$')
        self.assertNotIn('product-architecture-coach', data['local'])
        self.assertIn('product-architecture-coach', data['retired'])

    def test_validate_rejects_duplicates_and_unpinned_cli(self):
        with self.assertRaisesRegex(Stop, 'more than once'):
            manifest(retired=['own'])
        with self.assertRaisesRegex(Stop, 'pin'):
            manifest(cli='skills')

    def test_findings_cover_missing_retired_and_broken_links(self):
        self.skill('old')
        self.skill('docx')
        (self.home.agents/'gone').symlink_to('missing')
        kinds = {(k, n) for k, n, _ in skills.findings(manifest(), self.home, 'linux')}
        self.assertIn(('missing', 'own'), kinds)
        self.assertIn(('missing', 'up'), kinds)
        self.assertIn(('missing', 'Owner/Many'), kinds)
        self.assertNotIn(('missing', 'mac-only'), kinds)
        self.assertIn(('retired', 'old'), kinds)
        self.assertIn(('broken-link', 'gone'), kinds)

    def test_installed_tree_matches(self):
        for name in ('own', 'up', 'from-many'):
            self.skill(name)
        self.skill('docx')
        self.lock(up='Owner/One', **{'from-many': 'https://github.com/owner/many.git'})
        self.assertEqual(skills.findings(manifest(), self.home, 'linux'), [])
        self.assertEqual(skills.unmanaged(manifest(), self.home, 'linux'), [])

    def test_findings_detect_local_skill_content_drift(self):
        source = self.target/'source-skills'
        (source/'own'/'agents').mkdir(parents=True)
        (source/'own'/'SKILL.md').write_text('---\nname: own\nmetadata:\n  version: local.6\n---\nnew\n')
        (source/'own'/'agents'/'openai.yaml').write_text('policy:\n  allow_implicit_invocation: false\n')

        for name in ('up', 'from-many'):
            self.skill(name)
        self.lock(up='Owner/One', **{'from-many': 'Owner/Many'})

        # Stale deployed SKILL.md is caught even though the file exists.
        (self.home.agents/'own'/'agents').mkdir(parents=True)
        (self.home.agents/'own'/'SKILL.md').write_text('---\nname: own\nmetadata:\n  version: local.4\n---\nold\n')
        (self.home.agents/'own'/'agents'/'openai.yaml').write_text('policy:\n  allow_implicit_invocation: false\n')
        kinds = {(k, n) for k, n, _ in skills.findings(manifest(), self.home, 'linux', source=source)}
        self.assertEqual(kinds, {('drifted', 'own')})

        # Matching source and deployed files clears the finding.
        (self.home.agents/'own'/'SKILL.md').write_text((source/'own'/'SKILL.md').read_text())
        self.assertEqual(skills.findings(manifest(), self.home, 'linux', source=source), [])

        # Extra stale file in target is also detected as drift.
        (self.home.agents/'own'/'stale.md').write_text('leftover\n')
        kinds = {(k, n) for k, n, _ in skills.findings(manifest(), self.home, 'linux', source=source)}
        self.assertEqual(kinds, {('drifted', 'own')})

    def test_other_agent_trees_do_not_affect_verification_or_cleanup(self):
        for name in ('.claude', '.copilot'):
            other = self.target/name/'skills'/'old'
            other.mkdir(parents=True)
            (other.parent/'dangling').symlink_to('missing')
            self.assertNotIn('old', skills.unmanaged(manifest(), self.home, 'linux'))
            self.assertFalse(any(n in ('old', 'dangling') for _, n, _ in
                                 skills.findings(manifest(), self.home, 'linux')))
            skills.plan_changes(manifest(), self.home, 'linux', False)
            self.assertTrue(other.is_dir())

    def test_unmanaged_lists_hand_installed_skills_only(self):
        self.skill('hand-made')
        self.skill('tool-skill')
        self.skill('by-hand')
        self.assertEqual(skills.unmanaged(manifest(), self.home, 'linux'), ['hand-made'])

    def test_local_skills_kept_merges_without_leaking_to_repo(self):
        config = self.target/'chezmoi.json'
        config.write_text(json.dumps({'data': {'skills_kept': ['local-private']}}))
        args = SimpleNamespace(repo=ROOT, target=self.target, config=config)
        data = skills.load(args)
        self.assertIn('local-private', data['kept'])
        self.skill('local-private')
        self.assertEqual(skills.unmanaged(data, self.home, 'linux'), [])

    def test_backup_dir_is_unique_within_same_second(self):
        backup_a = skills.BackupDir(self.home)
        backup_b = skills.BackupDir(self.home)
        self.assertNotEqual(backup_a.ensure(), backup_b.ensure())

    def run_action(self, action, data, yes=True):
        args = SimpleNamespace(repo=ROOT, target=self.target, config=self.target/'none', action=action, yes=yes)
        calls = []
        with patch.object(skills, 'load', return_value=data), \
             patch.object(skills, 'run', side_effect=lambda command, **kw: calls.append((command, kw)) or b''), \
             patch.object(skills.shutil, 'which', side_effect=lambda name: '/usr/bin/'+name), \
             redirect_stdout(io.StringIO()) as out:
            try:
                skills.run_skills(args, ['Linux', 'x86_64'])
            except Stop as error:
                return calls, out.getvalue(), error
        return calls, out.getvalue(), None

    def test_plan_changes_nothing(self):
        self.skill('old')
        calls, out, _ = self.run_action('plan', manifest())
        self.assertEqual(calls, [])
        self.assertIn('back up ~/.agents/skills/old', out)
        self.assertTrue((self.home.agents/'old').is_dir())

    def test_install_backs_up_then_adds_with_pinned_cli(self):
        self.skill('old')
        self.skill('up')  # a repo-managed copy the upstream install replaces
        self.skill('docx')
        calls, out, error = self.run_action('install', manifest())
        self.assertIsNotNone(error)  # the mocked installer adds nothing, so verify still fails
        self.assertFalse((self.home.agents/'old').exists())
        self.assertFalse((self.target/'.claude').exists())
        self.assertFalse((self.target/'.copilot').exists())
        self.assertTrue((self.home.agents/'docx').is_dir())
        backups = list((self.target/'.local/state/dotfiles/skills-backup').glob('*/*'))
        self.assertEqual(sorted(p.name for p in backups), ['.agents_skills_old', '.agents_skills_up'])
        commands = [c for c, _ in calls]
        self.assertIn(['/usr/bin/npx', '-y', 'skills@1.10.1', 'add', 'Owner/One', '-g', '-y', '-s', 'up',
                       '-a', 'codex'], commands)
        self.assertTrue(all(kw['env']['HOME'] == str(self.target) for _, kw in calls))
        self.assertFalse(any('Owner/Mac' in c for c in commands))

    def test_upgrade_targets_only_installed_codex_skills_from_matching_sources(self):
        for name in ('up', 'from-many', 'unlisted', 'mac-only', 'manual'):
            self.skill(name)
        self.lock(up='Owner/One', unlisted='Owner/One', manual='Other/Repo',
                  **{'from-many': 'Owner/Many', 'gone': 'Owner/Many', 'mac-only': 'Owner/Mac'})
        calls, _, error = self.run_action('upgrade', manifest(), yes=False)
        self.assertIsNone(error)
        self.assertEqual([c[3:] for c, _ in calls], [
            ['add', 'Owner/One', '-g', '-y', '-s', 'up', '-a', 'codex'],
            ['add', 'Owner/Many', '-g', '-y', '-s', 'from-many', '-a', 'codex'],
        ])
        self.assertTrue(all(kw['env']['HOME'] == str(self.target) for _, kw in calls))

    def test_install_works_without_yes(self):
        self.skill('old')
        calls, _, error = self.run_action('install', manifest(), yes=False)
        self.assertIsNotNone(error)  # mocked installer adds nothing, so verify still fails
        self.assertTrue(any('add' in c for c, _ in calls))
        self.assertFalse((self.home.agents/'old').exists())


if __name__ == '__main__':
    unittest.main()
