import asyncio
import socket
from datetime import date
from app.db import Database
from app.monitoring import resolve_target


def test_independent_states(tmp_path):
    db = Database(tmp_path / 'test.db')
    sid = db.add_server(name='SWE', provider='Host', currency='USD', amount_minor=100, next_due=date.today().isoformat(), cycle='monthly')
    db.update_server_field(sid, 'ip', 'swe.example.com')
    db.update_server_field(sid, 'ip_secondary', '100.64.10.25')
    db.set_monitor_secondary(True)
    db.toggle_server_monitoring(sid)
    db.set_setting('monitor_failures','1')
    db.set_setting('monitor_recovery','1')
    assert db.update_monitor_result(sid, False, True) == (True, 'down')
    assert db.update_monitor_result(sid, True) == (False, None)
    assert db.down_monitored_servers()[0]['name'].endswith('доп. DNS/IP')
    assert db.update_monitor_result(sid, True, True) == (False, 'up')
    db.update_monitor_result(sid, False, True)
    db.set_monitor_secondary(False)
    assert not db.monitor_state(sid, True)['is_down']
    assert db.get_server(sid)['ip_secondary'] == '100.64.10.25'


def test_dns_order_and_change(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        addresses = ['192.0.2.20','192.0.2.10']
        async def fake(*args, **kwargs):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip,0)) for ip in addresses]
        monkeypatch.setattr(loop, 'getaddrinfo', fake)
        assert await resolve_target('swe.example.com', 1) == '192.0.2.10'
        addresses.reverse()
        assert await resolve_target('swe.example.com', 1) == '192.0.2.10'
        addresses[:] = ['192.0.2.20']
        assert await resolve_target('swe.example.com', 1) == '192.0.2.20'
    asyncio.run(run())
