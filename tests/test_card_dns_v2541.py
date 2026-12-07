import asyncio
import ast
from pathlib import Path
from app import monitoring


def test_card_dns_refresh_and_error(monkeypatch):
    values = iter(['192.0.2.1', '2001:db8::1'])
    async def resolve(target, timeout):
        assert target == 'vps.example.com'
        assert timeout == 3
        try:
            return next(values)
        except StopIteration:
            raise OSError('DNS error')
    monkeypatch.setattr(monitoring, 'resolve_target', resolve)
    for expected in ['192.0.2.1', '2001:db8::1', 'ошибка DNS']:
        assert asyncio.run(monitoring.card_address_suffix('vps.example.com')) == expected
    for target in ['', '192.0.2.5', '2001:db8::2']:
        assert asyncio.run(monitoring.card_address_suffix(target)) == ''


def test_card_address_rendering():
    from html import escape
    tree = ast.parse((Path(__file__).resolve().parents[1] / 'app/ui.py').read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'server_card')
    branch = next(n for n in fn.body if isinstance(n, ast.If) and ast.unparse(n.test) == "server.get('ip')")
    code = compile(ast.Module(body=[branch], type_ignores=[]), '<card-address>', 'exec')
    for target, suffix, expected in [('vps.example.com', '192.0.2.1', '<code>vps.example.com</code> (<code>192.0.2.1</code>)'), ('192.0.2.1', '', '<code>192.0.2.1</code>'), ('vps.example.com', 'ошибка DNS', '<code>vps.example.com</code> (<code>ошибка DNS</code>)')]:
        env = dict(server=dict(ip=target, address_suffix=suffix), emojis={}, lines=[], h=escape, e=lambda *args: 'IP')
        exec(code, env)
        assert env['lines'] == ['IP ' + expected]
