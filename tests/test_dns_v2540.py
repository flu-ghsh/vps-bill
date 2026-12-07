import asyncio
import socket
import pytest
from app import monitoring

@pytest.mark.parametrize('target', ['vps.example.com', 'host-name.example.com.', '192.0.2.1', '2001:db8::1'])
def test_valid_target(target):
    assert monitoring.normalize_target(target) == target

@pytest.mark.parametrize('target', ['https://example.com', 'example.com:22', '-host.example.com', '999.999.999.999', 'a..b', ''])
def test_invalid_target(target):
    with pytest.raises(ValueError):
        monitoring.normalize_target(target)

def test_dns_changes_between_checks(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        addresses = iter(['192.0.2.1', '192.0.2.2'])
        async def lookup(host, port, **kwargs):
            assert host == 'vps.example.com'
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (next(addresses), 0))]
        checked = []
        async def ping(ip, timeout):
            checked.append(ip)
            return True
        monkeypatch.setattr(loop, 'getaddrinfo', lookup)
        monkeypatch.setattr(monitoring, 'ping_probe', ping)
        for expected in ['192.0.2.1', '192.0.2.2']:
            ok, details = await monitoring.probe_host('vps.example.com', method='auto', port=22, timeout=1)
            assert ok and details['resolved_ip'] == expected
        assert checked == ['192.0.2.1', '192.0.2.2']
    asyncio.run(run())

def test_dns_failure(monkeypatch):
    async def fail(*args):
        raise socket.gaierror('not found')
    monkeypatch.setattr(monitoring, 'resolve_target', fail)
    ok, details = asyncio.run(monitoring.probe_host('missing.example.com', method='auto', port=22, timeout=1))
    assert not ok and details['dns'] == 'error' and details['resolved_ip'] == ''
    assert details['ping'] == details['tcp'] == 'skip'

def test_literal_ip_no_dns(monkeypatch):
    async def run():
        async def fail(*args, **kwargs):
            raise AssertionError('unexpected DNS lookup')
        monkeypatch.setattr(asyncio.get_running_loop(), 'getaddrinfo', fail)
        assert await monitoring.resolve_target('2001:db8::1', 1) == '2001:db8::1'
    asyncio.run(run())
