#!/usr/bin/env python3
"""Exercise fresh/restart/upgrade, the RPC login, forwarded TCP/UDP and the
installed callback, then check tag absence."""
import base64
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid


def module(path):
    spec = importlib.util.spec_from_file_location('release_helper', Path(__file__).resolve().parent.parent / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


registry = module('release/registry-check.py')
selector = module('scripts/select-peer-port.py')
filler = module('scripts/fill-settings.py')
PREFIX = 'transmission-port-test-' + uuid.uuid4().hex[:12]
NEW_VERSION = '4.1.5'
OLD_VERSION = '4.1.5'
# Every character that used to break the sed fill: / & " \\ plus ' and $.
PASSWORD = 'Pa/ss&w"o' + "'rd$" + '\\9-x'
# A magnet with no peers: it only has to survive the upgrade in the resume files.
TEST_HASH = (uuid.uuid4().hex + uuid.uuid4().hex)[:40]
CALLBACK = 'https://api.cylo.net/v1/apps/installed/transmission-catalogue-test'
containers = []


def docker(*args, check=True):
    result = subprocess.run(['docker', *args], text=True, capture_output=True, timeout=120)
    if check and result.returncode:
        raise RuntimeError(f'Docker {args[0]} failed: {result.stderr.strip()}')
    return result.stdout.strip()


def free_ports():
    held = []
    try:
        ports = []
        for _ in range(2):
            tcp = socket.socket()
            tcp.bind(('127.0.0.1', 0))
            port = tcp.getsockname()[1]
            udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp.bind(('127.0.0.1', port))
            held.extend((tcp, udp))
            ports.append(port)
        return ports
    finally:
        for sock in held:
            sock.close()


def helpers():
    for rows in ('combined:42000:42000,tcp:80:43000', 'tcp:80:43000,combined:42000:42000'):
        assert selector.select_port(rows) == 42000
    for rows in ('', 'tcp:80:43000', 'combined:42000:42001,tcp:80:43000',
                 'combined:42000:42000,combined:42001:42001',
                 'combined:0:0,tcp:80:43000', 'udp:42000:42000,tcp:80:43000'):
        try:
            selector.select_port(rows)
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted invalid mapping')
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'settings.json'
        for peer, random in [('peer-port', 'peer-port-random-on-start'), ('peer_port', 'peer_port_random_on_start')]:
            path.write_text(json.dumps({peer: 41000, random: True, 'speed-limit-down': 731}))
            path.chmod(0o640)
            selector.update_settings(path, 42000)
            assert json.loads(path.read_text()) == {peer: 42000, random: False, 'speed-limit-down': 731}
            assert path.stat().st_mode & 0o777 == 0o640
        template = Path(__file__).resolve().parent.parent / 'sources' / 'settings.json'
        path.write_text(template.read_text())
        assert filler.fill(path, 'porttest', PASSWORD, '42000')
        config = json.loads(path.read_text())
        assert (config['rpc-username'], config['rpc-password'], config['peer-port']) == ('porttest', PASSWORD, 42000)
        assert not filler.fill(path, 'porttest', 'another-password', '43000'), 'refilled a filled file'
        for key in ('rpc-password', 'rpc_password'):
            path.write_text(json.dumps({key: 'TR_PASS', 'rpc-username': 'kept'}))
            assert filler.fill(path, 'porttest', PASSWORD, '42000')
            assert json.loads(path.read_text()) == {key: PASSWORD, 'rpc-username': 'kept'}
        path.write_text(json.dumps({'rpc-password': 'TR_PASS'}))
        try:
            filler.fill(path, 'porttest', '', '42000')
        except ValueError:
            pass
        else:
            raise AssertionError('Filled a placeholder without a password')
    print('PASS mapping validation, settings preservation and settings fill', flush=True)


def start(name, image, ports, stub, combined, upgraded=False, password=PASSWORD):
    peer, web = ports
    args = ['run', '-d', '--name', name, '--platform', 'linux/amd64',
            '--network', PREFIX, '--init', '--log-driver', 'none',
            '--mount', f'type=volume,src={PREFIX},dst=/torrents',
            '--mount', f'type=bind,src={stub},dst=/release-test/bin,readonly',
            '-e', 'PATH=/release-test/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
            '-e', 'INSTANCE_ID=transmission-catalogue-test',
            '-e', 'USERNAME=porttest', '-e', 'PASSWORD=' + password,
            '-e', f'LISTENING_PORT={web if upgraded else peer}',
            '-p', f'127.0.0.1:{peer}:{peer}/tcp', '-p', f'127.0.0.1:{web}:80/tcp']
    if combined:
        rows = [f'combined:{peer}:{peer}', f'tcp:80:{web}']
        if upgraded:
            rows.reverse()
        args.extend(['-e', 'APPBOX_PORTS=' + ','.join(rows), '-p', f'127.0.0.1:{peer}:{peer}/udp'])
    containers.append(name)
    docker(*args, image)


def rpc(web, method='session-get', arguments=None, password=PASSWORD):
    body = {'method': method}
    if arguments is not None:
        body['arguments'] = arguments
    request = urllib.request.Request(f'http://127.0.0.1:{web}/transmission/rpc',
        data=json.dumps(body).encode(), headers={
            'Content-Type': 'application/json',
            'Authorization': 'Basic ' + base64.b64encode(('porttest:' + password).encode()).decode()})
    try:
        response = urllib.request.urlopen(request, timeout=3)
    except urllib.error.HTTPError as error:
        if error.code != 409:
            raise
        request.add_header('X-Transmission-Session-Id', error.headers['X-Transmission-Session-Id'])
        response = urllib.request.urlopen(request, timeout=3)
    with response:
        payload = json.load(response)
    assert payload['result'] == 'success', payload
    return payload['arguments']


def refused(web, password):
    try:
        rpc(web, password=password)
    except urllib.error.HTTPError as error:
        return error.code == 401
    return False


def stored_password(name):
    config = json.loads(docker('exec', name, 'cat', '/torrents/config/transmission/settings.json'))
    return config['rpc-password']


def verify(name, ports, combined, version, preserved=False, callback=False,
           password=PASSWORD, wrong='TR_PASS'):
    peer, web = ports
    bindings = json.loads(docker('inspect', '--format', '{{json .HostConfig.PortBindings}}', name))
    expected = {f'{peer}/tcp', '80/tcp'} | ({f'{peer}/udp'} if combined else set())
    assert set(bindings) == expected, bindings
    deadline = time.monotonic() + 90
    while True:
        try:
            config = rpc(web, password=password)
            assert refused(web, wrong), 'RPC accepted the wrong password'
            assert config['peer-port'] == peer and config['peer-port-random-on-start'] is False, config
            assert config['dht-enabled'] and config['utp-enabled']
            assert config['version'].split()[0] == version, config['version']
            if preserved:
                assert config['speed-limit-down'] == 731, config
                assert docker('exec', name, 'cat', '/torrents/catalogue-test-marker') == 'preserved'
                torrents = rpc(web, 'torrent-get', {'fields': ['hashString']}, password=password)['torrents']
                assert TEST_HASH in [t['hashString'] for t in torrents], torrents
            if callback:
                # The callback runs in the background after supervisord starts.
                docker('exec', name, 'test', '!', '-e', '/etc/appbox_callback_pending')
                calls = docker('exec', name, 'cat', '/tmp/appbox-callback-stub.log').splitlines()
                assert sum(CALLBACK in call for call in calls) == 1, calls
            with socket.create_connection(('127.0.0.1', peer), timeout=2):
                pass
            if combined:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.settimeout(2)
                    udp.sendto(b'd1:ad2:id20:abcdefghijklmnopqrste1:q4:ping1:t2:ab1:y1:qe', ('127.0.0.1', peer))
                    reply, _ = udp.recvfrom(4096)
                    assert b'1:t2:ab' in reply and b'1:y1:r' in reply
            status = docker('exec', name, 'supervisorctl', 'status')
            states = {line.split()[0]: line.split()[1] for line in status.splitlines() if len(line.split()) > 1}
            assert states.get('transmission') == 'RUNNING', status
            break
        except (AssertionError, OSError, RuntimeError, ValueError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)
    print(f'PASS {name}: Transmission {version}, RPC login and settings, web and peer TCP'
          + ('; forwarded UDP DHT answered' if combined else '')
          + ('; settings and torrents kept' if preserved else '')
          + ('; installed callback sent once' if callback else ''), flush=True)


def main(image):
    if image != registry.EXPECTED:
        raise SystemExit('Unexpected release image')
    assert docker('image', 'inspect', '--format', '{{.Architecture}}', image) == 'amd64'
    helpers()
    with tempfile.TemporaryDirectory(prefix=PREFIX) as directory:
        stub = Path(directory)
        stub.chmod(0o755)
        curl = stub / 'curl'
        # Answer only the Appbox installed callback; local RPC calls from
        # transcheck go to the real curl. Images before 4.1.5 grep the
        # response for 200; 4.1.5 and later read the status from -w.
        curl.write_text('''#!/bin/sh
case "$*" in
*api.cylo.io/v1/apps/installed/*|*api.cylo.net/v1/apps/installed/*)
    printf '%s\\n' "$*" >> /tmp/appbox-callback-stub.log
    for arg in "$@"; do
        [ "$arg" = '%{http_code}' ] && { printf 200; exit 0; }
    done
    printf 'HTTP/1.1 200 OK\\r\\n\\r\\n'
    exit 0 ;;
esac
exec /usr/bin/curl "$@"
''')
        curl.chmod(0o755)
        docker('network', 'create', PREFIX)
        docker('volume', 'create', PREFIX)
        try:
            fresh = PREFIX + '-fresh'
            ports = free_ports()
            start(fresh, image, ports, stub, True)
            verify(fresh, ports, True, NEW_VERSION, callback=True)
            docker('restart', fresh)
            verify(fresh, ports, True, NEW_VERSION, callback=True)
            # The restart made Transmission save its salted hash of PASSWORD.
            fresh_hash = stored_password(fresh)
            assert fresh_hash.startswith('{') and not filler.is_placeholder(fresh_hash), 'hash taken for TR_PASS'
            with tempfile.TemporaryDirectory() as scratch:
                kept = Path(scratch) / 'settings.json'
                kept.write_text(json.dumps({'rpc-username': 'porttest', 'rpc-password': fresh_hash}))
                assert not filler.fill(kept, 'porttest', 'a-changed-appbox-password', '42000'), 'replaced a real password'
            docker('rm', '-f', fresh)
            containers.remove(fresh)
            # Reset the disposable volume before creating a genuine old install.
            docker('volume', 'rm', PREFIX)
            docker('volume', 'create', PREFIX)
            old = PREFIX + '-old'
            old_ports = free_ports()
            # The previous image's sed fill fails on "/", so Transmission
            # takes TR_PASS as the password and refuses PASSWORD.
            start(old, registry.PREVIOUS, old_ports, stub, True)
            verify(old, old_ports, True, OLD_VERSION, password='TR_PASS', wrong=PASSWORD)
            rpc(old_ports[1], 'torrent-add', {'filename': 'magnet:?xt=urn:btih:' + TEST_HASH, 'paused': True},
                password='TR_PASS')
            docker('exec', old, 'supervisorctl', 'stop', 'transmission')
            # Transmission has saved its salted hash of TR_PASS, the state of the live installs.
            old_hash = stored_password(old)
            assert old_hash.startswith('{') and filler.is_placeholder(old_hash), 'hash of TR_PASS not recognised'
            code = "import json,pathlib;p=pathlib.Path('/torrents/config/transmission/settings.json');c=json.loads(p.read_text());c['speed-limit-down']=731;p.write_text(json.dumps(c));pathlib.Path('/torrents/catalogue-test-marker').write_text('preserved')"
            docker('exec', old, 'python3', '-c', code)
            docker('stop', old)
            docker('rm', old)
            containers.remove(old)
            upgraded = PREFIX + '-upgraded'
            new_ports = [free_ports()[0], old_ports[1]]
            start(upgraded, image, new_ports, stub, True, upgraded=True)
            verify(upgraded, new_ports, True, NEW_VERSION, preserved=True, callback=True)
            docker('restart', upgraded)
            verify(upgraded, new_ports, True, NEW_VERSION, preserved=True, callback=True)
        finally:
            for name in containers:
                docker('rm', '-f', name, check=False)
            docker('volume', 'rm', PREFIX, check=False)
            docker('network', 'rm', PREFIX, check=False)
    registry.require_absent(image)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: release-gate.py IMAGE')
    main(sys.argv[1])
