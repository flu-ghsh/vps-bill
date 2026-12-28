from app.monitor_report import render_report


def test_single_rich_report_with_both_addresses():
    servers = []
    statuses = []
    for i in range(18):
        servers.extend([dict(name=f'vps-{i}', ip='192.0.2.1'), dict(name=f'vps-{i}', ip='100.64.1.1', _secondary=True)])
        statuses.extend([('🔴 Не отвечает на Ping' if i == 0 else '🟢 Доступен', '192.0.2.1'), ('🟢 Доступен', '100.64.1.1')])
    servers.append(dict(name='missing', ip=''))
    statuses.append(('⚪ DNS/IP не указан', ''))
    pages = list(render_report(servers, statuses))
    assert len(pages) == 1
    rich, plain = pages[0]
    assert rich.count('<table') == 1
    assert rich.count('Осн.') == 19 and rich.count('Доп.') == 18
    assert '<h2>🟠 Частично доступны · 1</h2>' in rich
    assert '<details><summary>🟢 Доступны · 17</summary>' in rich
    assert '<details><summary>⚪ Без DNS/IP · 1</summary>' in rich
