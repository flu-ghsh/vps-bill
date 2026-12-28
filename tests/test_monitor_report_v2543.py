from app.monitor_report import render_report


def test_report_groups_and_escapes():
    servers = [{'name':'swe.example.com','ip':'swe.example.com'}, {'name':'swe.example.com','ip':'100.64.1.1','_secondary':True}, {'name':'<missing>'}]
    statuses = [('🔴 Не отвечает на Ping','192.0.2.1'),('🟢 Доступен','100.64.1.1'),('⚪ DNS/IP не указан','')]
    rich, plain = list(render_report(servers,statuses))[0]
    assert '<table bordered striped compact>' in rich and 'Частично доступны' in rich
    assert rich.index('Не отвечает на Ping') < rich.index('Без DNS/IP · 1')
    assert 'swe.example.com</b>' in rich and 'Осн. — <code>192.0.2.1</code>' in rich
    assert 'Доп. — <code>100.64.1.1</code>' in rich
    assert '&lt;missing&gt;' in plain and '<missing>' not in rich


def test_pages_preserve_all_addresses():
    servers = [{'name':f'vps-{i:04d}', 'ip':'192.0.2.1'} for i in range(150)]
    pages = list(render_report(servers,[('🟢 Доступен','192.0.2.1')]*len(servers), fallback=True))
    assert len(pages)>1
    assert all(len(plain)<4096 for _,plain in pages)
    assert sum(plain.count('• ') for _,plain in pages)==150
