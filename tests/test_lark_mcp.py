"""Offline behavior of the Feishu MCP wrappers: fake op, npx and token endpoint in a temporary HOME."""
import http.server
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SECRET = 'fake-app-secret-0123'
# Any one of these scopes satisfies the tool, from the permission requirements in the Feishu open
# platform API docs (lark-mcp 0.5.1 tools). Keep in step with the presets in lark-mcp/lark-token.
TOOL_SCOPES = {
    'im.v1.chat.list': 'im:chat im:chat:readonly im:chat:read im:chat.group_info:readonly',
    'im.v1.chat.search': 'im:chat im:chat:readonly im:chat:read im:chat.group_info:readonly',
    'im.v1.chatMembers.get': 'im:chat im:chat:readonly im:chat.members:read im:chat.group_info:readonly',
    'search.v2.message.create': 'search:message',
    'docx.builtin.search': 'search:docs:read drive:drive drive:drive:readonly',
    'docx.v1.document.rawContent': 'docx:document docx:document:readonly',
    'docx.v1.documentBlock.list': 'docx:document docx:document:readonly',
    'wiki.v2.space.getNode': 'wiki:node:read wiki:wiki wiki:wiki:readonly',
    'wiki.v1.node.search': 'wiki:wiki wiki:wiki:readonly',
    'wiki.v2.spaceNode.list': 'wiki:node:retrieve wiki:wiki wiki:wiki:readonly',
    'bitable.v1.appTable.list': 'base:table:read bitable:app bitable:app:readonly',
    'bitable.v1.appTableField.list': 'base:field:read bitable:app bitable:app:readonly',
    'bitable.v1.appTableRecord.search': 'base:record:retrieve bitable:app bitable:app:readonly',
    'calendar.v4.calendar.primary': 'calendar:calendar:read calendar:calendar:readonly',
    'calendar.v4.calendarEvent.list': 'calendar:calendar calendar:calendar.event:read calendar:calendar:readonly',
    'calendar.v4.calendarEvent.get': 'calendar:calendar calendar:calendar.event:read calendar:calendar:readonly',
    'calendar.v4.freebusy.list': 'calendar:calendar calendar:calendar.free_busy:read calendar:calendar:readonly',
    'task.v2.task.list': 'task:task:read task:task:write',
    'task.v2.task.get': 'task:task:read task:task:write',
    'drive.v1.fileComment.list': 'docs:doc docs:doc:readonly docs:document.comment:read drive:drive drive:drive:readonly',
    'docx.v1.documentBlock.get': 'docx:document docx:document:readonly',
    'docx.v1.documentBlockChildren.get': 'docx:document docx:document:readonly',
    'docx.v1.document.create': 'docx:document docx:document:create',
    'docx.v1.documentBlock.patch': 'docx:document',
    'docx.v1.documentBlock.batchUpdate': 'docx:document',
    'docx.v1.documentBlockChildren.create': 'docx:document',
    'docx.v1.documentBlockDescendant.create': 'docx:document',
    # Uploads the Markdown (drive media upload_all), then creates and polls an import task.
    'docx.builtin.import': ('docs:document.media:upload docx:document drive:drive', 'docs:document:import drive:drive'),
    'drive.v1.fileComment.create': 'docs:doc docs:document.comment:create docs:document.comment:write_only drive:drive',
    'wiki.v2.spaceNode.create': 'wiki:node:create wiki:wiki',
    'bitable.v1.app.create': 'base:app:create bitable:app',
    'bitable.v1.appTable.create': 'base:table:create bitable:app',
    'bitable.v1.appTableRecord.create': 'base:record:create bitable:app',
    'bitable.v1.appTableRecord.update': 'base:record:update bitable:app',
    'bitable.v1.appTableRecord.batchUpdate': 'base:record:update bitable:app',
    'calendar.v4.calendarEvent.create': 'calendar:calendar calendar:calendar.event:create',
    'calendar.v4.calendarEvent.patch': 'calendar:calendar calendar:calendar.event:update',
    'task.v2.task.create': 'task:task:write task:task:writeonly',
    'task.v2.task.patch': 'task:task:write task:task:writeonly',
    'task.v2.task.addMembers': 'task:personnel:writeonly task:task:write',
    'task.v2.task.addReminders': 'task:task:write task:task:writeonly',
    'task.v2.comment.create': 'task:comment:write task:comment:writeonly',
}
# Tools that only accept a tenant token (dropped in user_access_token mode) or that manage sharing.
FORBIDDEN = {'im.v1.message.list', 'im.v1.message.get', 'im.v1.message.create', 'im.v1.chat.create',
             'contact.v3.user.batchGetId', 'drive.v1.permissionMember.create'}
# Load the rendered lark-token with its token endpoint pointed at the local stub.
DRIVER = '''import os, runpy, sys, urllib.request
real = urllib.request.urlopen
def urlopen(req, timeout=None):
    req.full_url = os.environ["STUB_URL"]
    return real(req, timeout=timeout)
urllib.request.urlopen = urlopen
sys.argv = ["lark-token", *sys.argv[1:]]
runpy.run_path(os.environ["LARK_TOKEN_SCRIPT"], run_name="__main__")
'''


class TokenStub(http.server.ThreadingHTTPServer):
    """Feishu token endpoint in which every refresh token works once and is rotated."""

    def __init__(self):
        super().__init__(('127.0.0.1', 0), StubHandler)
        self.lock = threading.Lock()
        self.valid = {'rt-0'}
        self.refreshes = 0
        self.delay = 0.0
        self.fail = None
        self.expires_in = 7200
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f'http://127.0.0.1:{self.server_address[1]}/token'


class StubHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        server = self.server
        assert body['client_secret'] == SECRET
        if server.fail:
            return self.reply(*server.fail)
        with server.lock:
            ok = body.get('refresh_token') in server.valid
            server.valid.discard(body.get('refresh_token'))
            if ok:
                server.refreshes += 1
                n = server.refreshes
        if not ok:
            return self.reply(400, {'code': 20064, 'error_description': 'refresh token revoked'})
        time.sleep(server.delay)
        with server.lock:
            server.valid.add(f'rt-{n}')
        self.reply(200, {'code': 0, 'access_token': f'at-{n}', 'refresh_token': f'rt-{n}', 'expires_in': server.expires_in,
                         'refresh_token_expires_in': 604800, 'scope': ' '.join(server.scope)})

    def reply(self, status, data):
        raw = json.dumps(data).encode() if isinstance(data, dict) else data
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


class LarkMcpTests(unittest.TestCase):
    def setUp(self):
        path = os.environ['PATH']
        self.addCleanup(lambda: self.assertEqual(os.environ['PATH'], path))
        tmp = tempfile.TemporaryDirectory(prefix='lark-mcp-test-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root/'home'
        self.bin = self.home/'bin'
        self.bin.mkdir(parents=True)
        self.state = self.home/'.local/state/lark/token.json'
        self.write(self.root/'fake-op', '#!/bin/sh\ncase $2 in\n'
                   '  "op://Vault/Item/App ID") echo cli_fake ;;\n'
                   f'  "op://Vault/Item/App Secret") echo {SECRET} ;;\n'
                   '  op://Vault/Project/token) echo fake-project-token ;;\n'
                   '  *) echo "fake-op: $*" >&2; exit 1 ;;\nesac\n')
        data = {'lark_op_item': 'op://Vault/Item', 'lark_op_command': str(self.root/'fake-op'),
                'lark_project_op_ref': 'op://Vault/Project/token'}
        self.write(self.root/'lark-token.py', self.render('lark-token', data))
        self.write(self.bin/'lark-token', f'#!/bin/sh\nexec "{sys.executable}" -I -c \'{DRIVER}\' "$@"\n')
        self.write(self.bin/'lark-mcp', self.render('lark-mcp', data))
        self.write(self.bin/'lark-project-mcp', self.render('lark-project-mcp', data))
        # Fake npx records what the real server would receive.
        self.write(self.bin/'npx', '#!/bin/sh\n{ for a; do printf "%s\\n" "$a"; done; } > "$TEST_ROOT/argv"\n'
                   'env > "$TEST_ROOT/env"\n')
        self.stub = TokenStub()
        self.addCleanup(self.stub.server_close)
        self.addCleanup(self.stub.shutdown)
        self.stub.scope = self.scopes('readwrite')
        self.env = {'HOME': str(self.home), 'PATH': '/usr/bin:/bin', 'TEST_ROOT': str(self.root),
                    'STUB_URL': self.stub.url, 'LARK_TOKEN_SCRIPT': str(self.root/'lark-token.py'),
                    'LARK_TOOLS': 'preset.default', 'LARK_TOKEN_MODE': 'auto', 'PYTHONDONTWRITEBYTECODE': '1'}

    def write(self, path, text):
        path.write_text(text)
        path.chmod(0o755)

    def render(self, name, data):
        source = (ROOT/f'home/bin/executable_{name}.tmpl').read_text()
        config = self.root/'chezmoi.json'
        config.write_text('{}')
        return subprocess.run(['chezmoi', '--config', config, '--source', self.root, '--destination', self.root,
                               '--persistent-state', self.root/'state.boltdb', '--override-data', json.dumps(data),
                               'execute-template', source], check=True, capture_output=True, text=True).stdout

    def scopes(self, preset):
        if not hasattr(self, 'presets'):
            # Loading the script prepends Homebrew to PATH; keep that out of this test process,
            # where it would shadow the other suites' mocks.
            ns = {'__name__': 'lark_token'}
            with patch.dict(os.environ):
                exec(compile((self.root/'lark-token.py').read_text(), 'lark-token', 'exec'), ns)
            self.presets = ns['PRESETS']
        return self.presets[preset]

    def save(self, expires_in, preset='readonly', refresh_in=604800, scope=None):
        self.state.parent.mkdir(parents=True, exist_ok=True)
        now = time.time()
        self.state.write_text(json.dumps({
            'access_token': 'at-0', 'refresh_token': 'rt-0', 'expires_at': now + expires_in,
            'refresh_expires_at': now + refresh_in, 'preset': preset,
            'scope': ' '.join(self.scopes(preset) if scope is None else scope)}))

    def run_(self, *args, okay=True):
        result = subprocess.run([str(a) for a in args], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode == 0, okay, result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        return result

    def mcp(self, *args, okay=True, name='lark-mcp'):
        (self.root/'argv').unlink(missing_ok=True)
        result = self.run_(self.bin/name, *args, okay=okay)
        self.assertEqual(result.stdout, '')  # stdout belongs to the MCP stream
        return result

    def launched(self):
        argv = (self.root/'argv').read_text().splitlines()
        env = dict(line.split('=', 1) for line in (self.root/'env').read_text().splitlines() if '=' in line)
        return argv, env

    def tools(self, preset):
        self.save(7200, preset='readwrite')
        self.mcp('--preset', preset)
        argv, _ = self.launched()
        return argv[argv.index('-t') + 1].split(',')

    # 1 + 3: user identity is fixed; secrets travel in the environment, not argv.
    def test_launch_pins_user_token_mode_and_keeps_secrets_out_of_argv(self):
        self.save(7200)
        self.mcp()
        argv, env = self.launched()
        self.assertEqual(argv[:9], ['-y', '@larksuiteoapi/lark-mcp@0.5.1', 'mcp', '-d', 'https://open.feishu.cn',
                                    '-l', 'zh', '--token-mode', 'user_access_token'])
        self.assertEqual(argv[9], '-t')
        self.assertEqual(len(argv), 11)
        for value in (SECRET, 'at-0', 'cli_fake'):
            self.assertFalse(any(value in a for a in argv), value)
        self.assertEqual((env['APP_ID'], env['APP_SECRET'], env['USER_ACCESS_TOKEN']), ('cli_fake', SECRET, 'at-0'))
        self.assertEqual(env['DOTENV_CONFIG_QUIET'], 'true')
        self.assertNotIn('LARK_TOOLS', env)
        self.assertNotIn('LARK_TOKEN_MODE', env)
        self.assertEqual(self.stub.refreshes, 0)

    # 6: readwrite extends readonly; neither has tenant-only or sharing tools.
    def test_readwrite_is_readonly_plus_writes_without_sharing(self):
        readonly, readwrite = self.tools('readonly'), self.tools('readwrite')
        self.assertEqual(len(set(readonly)), len(readonly))
        self.assertEqual(readwrite[:len(readonly)], readonly)
        self.assertFalse(FORBIDDEN & set(readwrite))
        for name in readwrite:
            self.assertFalse(name.startswith('preset.'), name)
            self.assertNotRegex(name, r'\.(delete|batchDelete|remove)', name)
        self.assertEqual(set(TOOL_SCOPES), set(readwrite))
        writes = set(readwrite) - set(readonly)
        self.assertFalse(any(re.search(r'\.(create|patch|update|batchUpdate|import|add)', t) for t in readonly
                             if t != 'search.v2.message.create'))
        self.assertIn('docx.v1.documentBlock.patch', writes)

    # full keeps an unattended agent's existing tools in auto token mode: calls run as the app unless
    # they pass useUAT: true, so message tools work and dual-identity tools default to the app.
    def test_full_uses_auto_mode_and_serves_from_a_readonly_login(self):
        self.save(7200, preset='readonly')
        self.mcp('--preset', 'full')
        argv, env = self.launched()
        self.assertEqual(argv[argv.index('--token-mode') + 1], 'auto')
        tools = argv[argv.index('-t') + 1].split(',')
        self.assertIn('preset.default', tools)
        self.assertIn('im.v1.message.get', tools)
        self.assertFalse(any(re.search(r'\.(delete|batchDelete|remove)', t) for t in tools))
        self.assertEqual(env['USER_ACCESS_TOKEN'], 'at-0')
        for preset in ('readonly', 'readwrite'):
            self.save(7200, preset='readwrite')
            self.mcp('--preset', preset)
            argv, _ = self.launched()
            self.assertEqual(argv[argv.index('--token-mode') + 1], 'user_access_token', preset)

    # 2: each preset's login scopes cover its tools, readonly asks for no write scope.
    def test_login_scopes_cover_each_preset(self):
        for preset in ('readonly', 'readwrite'):
            scopes = set(self.scopes(preset))
            self.assertIn('offline_access', scopes)
            for tool in self.tools(preset):
                needs = TOOL_SCOPES[tool]
                for options in (needs if isinstance(needs, tuple) else (needs,)):
                    self.assertTrue(scopes & set(options.split()), f'{preset}: {tool} needs one of {options}')
        self.assertLess(set(self.scopes('readonly')), set(self.scopes('readwrite')))
        self.assertFalse(any(s.endswith((':create', ':update', ':write', ':writeonly', ':upload', ':import'))
                             or s in ('docx:document', 'bitable:app', 'wiki:wiki', 'drive:drive')
                             for s in self.scopes('readonly')))

    def test_upgrading_to_readwrite_requires_new_login(self):
        self.save(7200, preset='readonly')
        result = self.mcp('--preset', 'readwrite', okay=False)
        self.assertIn('lark-token login --preset readwrite', result.stderr)
        self.assertFalse((self.root/'argv').exists())
        # A readwrite login also serves readonly; a grant missing scopes is caught too.
        self.save(7200, preset='readwrite')
        self.mcp()
        self.save(7200, preset='readwrite', scope=self.scopes('readonly'))
        self.assertIn('docx:document', self.mcp('--preset', 'readwrite', okay=False).stderr)

    def test_extra_arguments_and_unknown_presets_are_refused(self):
        self.save(7200)
        for args in (['-t', 'preset.default'], ['--preset', 'readonly', '-t', 'x'], ['--debug'], ['--preset'],
                     ['--preset', 'admin'], ['--config', '/tmp/x.json']):
            self.assertEqual(self.mcp(*args, okay=False).returncode, 2, args)
        self.assertFalse((self.root/'argv').exists())

    def test_missing_token_or_credentials_stop_before_launch(self):
        self.assertIn('run lark-token login', self.mcp(okay=False).stderr)
        self.save(7200)
        (self.root/'fake-op').write_text('#!/bin/sh\necho "fake-op: locked" >&2\nexit 1\n')
        self.mcp(okay=False)
        self.assertFalse((self.root/'argv').exists())

    # 4: the server cannot refresh a handed-in token, so every (re)start gets at least an hour.
    def test_restart_after_expiry_refreshes_before_launch(self):
        for left in (-60, 1800):
            self.stub.valid = {'rt-0'}
            self.save(left)
            self.mcp()
            _, env = self.launched()
            self.assertEqual(env['USER_ACCESS_TOKEN'], f'at-{self.stub.refreshes}')
            saved = json.loads(self.state.read_text())
            self.assertGreater(saved['expires_at'] - time.time(), 3600)
            self.assertEqual(saved['refresh_token'], f'rt-{self.stub.refreshes}')
        self.assertEqual(self.stub.refreshes, 2)
        self.mcp()  # a token with more than an hour left is reused
        self.assertEqual(self.stub.refreshes, 2)

    def test_expired_refresh_token_and_endpoint_errors_ask_for_login(self):
        self.save(-60, refresh_in=-1)
        self.assertIn('lark-token login', self.mcp(okay=False).stderr)
        self.assertEqual(self.stub.refreshes, 0)
        self.save(-60)
        self.stub.valid = set()
        self.assertIn('20064 refresh token revoked; run lark-token login', self.mcp(okay=False).stderr)
        self.stub.fail = (502, b'<html>bad gateway</html>')
        self.assertIn('token request failed: 502', self.mcp(okay=False).stderr)
        self.env['STUB_URL'] = 'http://127.0.0.1:9/token'
        self.assertIn('token request failed', self.mcp(okay=False).stderr)

    def test_scopes_trimmed_by_a_refresh_stop_the_first_launch(self):
        self.save(-60, preset='readwrite')
        self.stub.scope = self.scopes('readonly')
        self.assertIn('docx:document', self.mcp('--preset', 'readwrite', okay=False).stderr)
        self.assertFalse((self.root/'argv').exists())
        saved = json.loads(self.state.read_text())  # the rotated refresh token is kept
        self.assertEqual((saved['refresh_token'], self.stub.refreshes), ('rt-1', 1))
        self.mcp()  # readonly still works with the trimmed grant
        self.assertEqual(self.stub.refreshes, 1)

    def test_short_lived_token_is_refused_instead_of_promising_an_hour(self):
        self.save(-60)
        self.stub.expires_in = 1800
        self.assertIn('valid for only', self.mcp(okay=False).stderr)
        self.assertEqual(json.loads(self.state.read_text())['refresh_token'], 'rt-1')

    def test_project_mcp_keeps_stdout_clean_and_takes_no_arguments(self):
        self.mcp(name='lark-project-mcp')
        argv, env = self.launched()
        self.assertEqual(argv, ['-y', '@lark-project/mcp@0.0.1', '--domain', 'https://project.feishu.cn'])
        self.assertEqual((env['MCP_USER_TOKEN'], env['DOTENV_CONFIG_QUIET']), ('fake-project-token', 'true'))
        for args in (['--debug'], ['--user_token', 'x'], ['--domain', 'https://example.invalid']):
            self.assertEqual(self.mcp(*args, okay=False, name='lark-project-mcp').returncode, 2, args)
        self.assertFalse((self.root/'argv').exists())

    # 5: concurrent starts serialize; only one spends the refresh token and all see its result.
    def test_concurrent_refresh_spends_the_refresh_token_once(self):
        self.save(-60)
        self.stub.delay = 0.3
        procs = [subprocess.Popen([self.bin/'lark-token', 'access'], env=self.env, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(6)]
        results = [(p.wait(timeout=60), *p.communicate()) for p in procs]
        for code, out, err in results:
            self.assertEqual(code, 0, err)
            self.assertEqual(out, 'at-1\n')
        self.assertEqual(self.stub.refreshes, 1)
        self.assertEqual(json.loads(self.state.read_text())['refresh_token'], 'rt-1')

    def test_state_files_are_private_even_if_they_were_not(self):
        self.save(-60)
        self.state.parent.chmod(0o755)
        self.state.chmod(0o644)
        out = self.run_(self.bin/'lark-token', 'refresh')
        self.assertEqual(out.stdout, '')  # safe for a timer: no token on stdout
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.state.parent.stat().st_mode), 0o700)
        self.assertEqual(sorted(p.name for p in self.state.parent.iterdir()), ['token.json', 'token.lock'])
        self.assertEqual(self.stub.refreshes, 1)


if __name__ == '__main__':
    unittest.main()
