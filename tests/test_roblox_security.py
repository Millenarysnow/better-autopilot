"""Security and lifecycle regressions using fake plugins, scratch settings and loopback test servers."""

import json
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer

import pytest
import requests
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect

from autopilot import account, bridge


@pytest.fixture
def local_bridge(monkeypatch):
    import websockets.sync.server

    listening = threading.Event()
    servers = {}
    serve = websockets.sync.server.serve
    serve_http = bridge.serve_http

    def websocket(*args, **kwargs):
        servers['ws'] = serve(*args, **kwargs)
        return servers['ws']

    def http(*args, **kwargs):
        servers['http'] = serve_http(*args, **kwargs)
        listening.set()
        return servers['http']

    monkeypatch.setattr(websockets.sync.server, 'serve', websocket)
    monkeypatch.setattr(bridge, 'serve_http', http)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(bridge.serve_local, port=0, http_port=0, wait=5, announce_as=None)
        assert listening.wait(5)
        url = f"ws://127.0.0.1:{servers['ws'].socket.getsockname()[1]}"
        base = f"http://127.0.0.1:{servers['http'].server_port}/v1/http/"
        with connect(url + '/v1/bridge', proxy=None) as native:
            native.send(json.dumps({'type': 'hello', 'protocol': 1, 'engine': 'roblox'}))
            assert json.loads(native.recv(timeout=3))['type'] == 'welcome'
            link = future.result(timeout=5)
            try:
                yield url, base, link
            finally:
                link.server.shutdown()


def test_browser_origins_cannot_take_over_bridge_or_join_pipe(local_bridge):
    url, _, link = local_bridge
    for origin in ('https://untrusted.invalid', 'null', ''):
        for path in ('/v1/bridge', '/v1/pipe/' + link.session):
            with pytest.raises(InvalidStatus) as error:
                connect(url + path, origin=origin, proxy=None)
            assert error.value.response.status_code == 403
            assert link.server_state['current'] is link


def test_http_rejects_browser_requests_before_creating_or_using_peers(local_bridge):
    _, base, link = local_bridge
    for origin in ('https://untrusted.invalid', 'null', ''):
        for route in ('open', 'send?peer=missing', 'close?peer=missing'):
            response = requests.post(base + route, data='{}', headers={'Origin': origin}, timeout=3)
            assert response.status_code == 403
        assert requests.get(base + 'poll?peer=missing', headers={'Origin': origin}, timeout=3).status_code == 403
    assert not link.server_state['peers']
    peer = requests.post(base + 'open', timeout=3).json()['peer']
    try:
        assert requests.post(base + 'send?peer=' + peer,
                             json=[{'type': 'hello', 'protocol': 1}], timeout=3).status_code == 200
        welcome = requests.get(base + 'poll?peer=' + peer, timeout=3).json()
        assert welcome[0]['type'] == 'welcome'
    finally:
        requests.post(base + 'close?peer=' + peer, timeout=3)


def test_a_refused_request_is_read_whole_before_its_answer(local_bridge):
    # A refusal that left the body unread closed the connection with data still in it, which the operating system
    # answers with a reset the client can see before the refusal (Windows: ConnectionAbortedError 10053, now and then
    # in CI; every time with a big body), and on the agent service's kept-open connections the body was read as the next
    # request. So a big body is refused cleanly, and the connection's next request is read as itself.
    import http.client

    from tools.roblox_dev import handler_for

    big = b'{"x": "' + b'y' * (1 << 20) + b'"}'
    _, base, _ = local_bridge
    host, port = base.split('/')[2].split(':')
    conn = http.client.HTTPConnection(host, int(port), timeout=5)
    try:
        conn.request('POST', '/v1/http/send?peer=missing', body=big,
                     headers={'Origin': 'https://untrusted.invalid', 'Content-Type': 'application/json'})
        refused = conn.getresponse()
        assert refused.status == 403 and b'native plugins only' in refused.read()
        conn.request('GET', '/v1/http/poll?peer=missing')  # (the same connection, kept open)
        nothing = conn.getresponse()
        assert nothing.status == 410 and b'no such connection' in nothing.read()
    finally:
        conn.close()

    dev = types.SimpleNamespace(eval=lambda *args: {'ok': True})
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(dev))
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        url = f'http://127.0.0.1:{server.server_port}/ctl'
        web = {'Origin': 'https://untrusted.invalid'}
        assert requests.post(url, data=big, headers=web, timeout=5).status_code == 403
        assert requests.post(url, data=big, headers={'Content-Type': 'text/plain'}, timeout=5).status_code == 415
    finally:
        server.shutdown()
        thread.join(3)
        server.server_close()


def test_dev_control_rejects_origins_and_simple_forms_without_evaluating():
    from tools.roblox_dev import handler_for

    calls = []
    dev = types.SimpleNamespace(eval=lambda *args: calls.append(args) or {'ok': True})
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler_for(dev))
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}/ctl'
    try:
        for origin in ('https://untrusted.invalid', 'null', ''):
            r = requests.post(url, data='{"code":"return 1","padding":"="}\r\n',
                              headers={'Origin': origin, 'Content-Type': 'text/plain'}, timeout=3)
            assert r.status_code == 403
            assert requests.post(url, json={'code': 'return 1'}, headers={'Origin': origin},
                                 timeout=3).status_code == 403
        assert requests.post(url, data='{"code":"return 1"}', timeout=3).status_code == 415
        assert calls == []
        assert requests.post(url, json={'code': 'return 1'}, timeout=3).json() == {'ok': True}
        assert calls == [('edit', 'return 1', 30.0)]
    finally:
        server.shutdown()
        thread.join(3)
        server.server_close()


def test_setup_and_account_reporting_do_not_change_active_run_environment(monkeypatch, write_jev):
    write_jev()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "active-llm-key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gateway.invalid/anthropic")
    sent = []
    link = types.SimpleNamespace(loopback=True, send=sent.append, hello={"engine": "roblox"})
    before = dict(account.os.environ)
    account.handle(link, {"type": "save_setup", "coding_agent": "claude",
                          "jev": {"base_url": "https://jev.invalid", "model": "model", "api_key": "next-jev-key"},
                          "keys": {"llm": "next-llm-key"}})
    assert sent[0] == {"type": "setup_saved", "ok": True}
    assert sent[-1]["mode"] == "own_keys"
    assert dict(account.os.environ) == before
    account.load_user_settings()
    assert account.os.environ["ANTHROPIC_API_KEY"] == "next-llm-key"
    assert account.jev_settings()["api_key"] == "next-jev-key"


@pytest.mark.parametrize("peer", [None, False])
def test_roblox_settings_cannot_be_written_by_a_non_loopback_peer(own_preferences, write_jev, peer):
    write_jev()
    before = own_preferences.read_bytes()
    sent = []
    link = types.SimpleNamespace(loopback=peer, hello={"engine": "roblox"}, send=sent.append)
    for frame, reply in (({"type": "save_preferences", "jev": {"model": "other"}}, "preferences_saved"),
                         ({"type": "save_setup", "jev": {"model": "other"}}, "setup_saved")):
        assert account.handle(link, frame)
        assert sent[-2]["type"] == reply and sent[-2]["ok"] is False
    assert own_preferences.read_bytes() == before


def test_last_pipe_member_leaving_cannot_remove_a_new_joiner():
    empty, release, joined, stop, trying = (threading.Event() for _ in range(5))

    class Members(list):
        def __bool__(self):
            if len(self) == 0 and not empty.is_set():
                empty.set()
                assert release.wait(3)
            return len(self) != 0

    class Peer:
        remote_address = ('127.0.0.1', 1)
        def __init__(self, wait=False):
            self.wait = wait
            self.sent = []
        def __iter__(self):
            if self.wait:
                joined.set()
                assert stop.wait(3)
            return iter(())
        def send(self, text):
            self.sent.append(text)

    state = {'pipes': {'key': Members()}, 'sessions': {}, 'pipes_lock': threading.Lock()}
    old, new = Peer(), Peer(True)
    leaving = threading.Thread(target=bridge.pipe, args=(old, 'key', state))
    def join():
        trying.set()
        bridge.pipe(new, 'key', state)
    joining = threading.Thread(target=join)
    leaving.start()
    try:
        assert empty.wait(3)
        joining.start()
        assert trying.wait(3)
        release.set()
        leaving.join(3)
        assert joined.wait(3)
        bridge.pipe_send(state, 'key', 'still reachable')
        assert new.sent == ['still reachable']
    finally:
        release.set()
        stop.set()
        leaving.join(3)
        if joining.ident:
            joining.join(3)
