import pytest
from app.monitor_report import render_report

@pytest.mark.parametrize('a,b,group', [('🟢','🟢','Доступны'),('🔴','🟢','Частично доступны'),('🟢','🔴','Частично доступны'),('🔴','🔴','Недоступны'),('⚪','🟢','Доступны'),('⚪','🔴','Недоступны')])
def test_pair(a,b,group):
    servers=[dict(name='VPS',ip='a.example'),dict(name='VPS',ip='100.64.1.1',_secondary=True)]
    rich,plain=next(render_report(servers,[(a+' status','192.0.2.1'),(b+' status','100.64.1.1')]))
    assert f'{group} · 1' in rich
    assert plain.count('<b>VPS</b>')==1
    assert 'Осн.' in plain and 'Доп.' in plain
    assert '<th>VPS</th>' in rich

def test_duplicate_names_and_paging():
    servers=[]
    for i in range(100):
        servers.extend([dict(name='same',ip=f'a{i}.example'),dict(name='same',ip=f'b{i}.example',_secondary=True)])
    pages=list(render_report(servers,[('🟢 Доступен','')]*200, fallback=True))
    assert sum(p.count('<b>same</b>') for _,p in pages)==100
    for _,p in pages:
        assert p.count('Осн.')==p.count('Доп.')
        assert len(p)<4096
