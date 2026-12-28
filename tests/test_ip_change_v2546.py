from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import pytest
from app.db import Database, SCHEMA_VERSION
from app.billing import sum_by_currency, ip_change_totals, payment_kind_label


def add(db, name='A', host='Cloud', cur='EUR', balance=None, rate=100):
    return db.add_server(name=name, provider=host, amount_minor=rate, currency=cur,
        next_due=(date.today()+timedelta(days=20)).isoformat(),
        cycle='monthly' if balance is None else 'daily',
        billing_mode='scheduled' if balance is None else 'balance', balance_minor=balance or 0)


def record(db, sid, token='one', amount=250, wallet=False, host='Cloud', cur='EUR'):
    return db.record_ip_change(sid, token, provider=host, currency=cur,
                              amount_minor=amount, from_balance=wallet)


def payments(db):
    return db.payments_between('2000-01-01','2100-01-01')


def test_direct_fee_and_historical_amount(tmp_path):
    db=Database(tmp_path/'db'); sid=add(db); before=db.get_server(sid)
    assert db.provider_ip_fee('Cloud','EUR') is None
    db.set_provider_ip_fee('Cloud','EUR',250)
    db.set_provider_ip_fee('Cloud','USD',900)
    assert db.provider_ip_fee('cloud','eur')==250
    assert record(db,sid)
    assert not record(db,sid)
    assert db.get_server(sid)==before
    db.set_provider_ip_fee('Cloud','EUR',500)
    with pytest.raises(ValueError): record(db,sid,'stale')
    assert record(db,sid,'new',500)
    assert sum_by_currency(payments(db))=={'EUR':750}
    assert ip_change_totals(payments(db))=={'EUR':750}
    assert payment_kind_label(payments(db)[0])=='Смена IP'
    db.set_provider_ip_fee('Cloud','EUR',None)
    assert db.provider_ip_fee('Cloud','EUR') is None
    assert db.provider_ip_fee('Cloud','USD')==900


def test_wallet_and_cash_totals(tmp_path):
    db=Database(tmp_path/'db'); a=add(db,balance=1000); b=add(db,'B',balance=0,rate=200)
    c=add(db,'C',cur='USD',balance=2000)
    db.topup_balance(a,1000)
    db.set_provider_ip_fee('Cloud','EUR',250)
    assert record(db,a,wallet=True)
    assert db.provider_balance('Cloud','EUR')['remaining_minor']==1750
    assert db.provider_balance('Cloud','USD')['remaining_minor']==2000
    assert db.get_server(a)['next_due']==db.get_server(b)['next_due']==(date.today()+timedelta(days=5)).isoformat()
    assert sum_by_currency(payments(db))=={'EUR':1000}
    assert ip_change_totals(payments(db))=={'EUR':250}
    assert record(db,b,'direct')
    assert sum_by_currency(payments(db))=={'EUR':1250}
    assert ip_change_totals(payments(db))=={'EUR':500}
    assert db.provider_balance('Cloud','EUR')['remaining_minor']==1750
    db.set_provider_ip_fee('Cloud','EUR',1800)
    with pytest.raises(ValueError): record(db,a,'too-much',1800,True)
    assert db.provider_balance('Cloud','EUR')['remaining_minor']==1750
    assert len(payments(db))==3


def test_concurrent_replay_and_zero(tmp_path):
    db=Database(tmp_path/'db'); sid=add(db,balance=1000)
    db.set_provider_ip_fee('Cloud','EUR',250)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda _: record(db,sid,wallet=True),range(12)))
    assert results.count(True)==1
    assert db.provider_balance('Cloud','EUR')['remaining_minor']==750
    assert len(payments(db))==1
    db.delete_payment(payments(db)[0]['id'])
    assert not record(db,sid,wallet=True)
    db.set_provider_ip_fee('Cloud','EUR',0)
    assert record(db,sid,'free',0)
    assert db.provider_balance('Cloud','EUR')['remaining_minor']==750
    assert ip_change_totals(payments(db))=={'EUR':0}


def test_migration_from_v13(tmp_path):
    path=tmp_path/'db'; db=Database(path); sid=add(db)
    db.record_payment_only(sid,100,'EUR',date.today().isoformat())
    with db.conn() as c:
        c.execute('ALTER TABLE payments DROP COLUMN kind')
        c.execute('DROP TABLE provider_ip_fees')
        c.execute("UPDATE meta SET value='13' WHERE key='schema_version'")
    db=Database(path)
    assert db.integrity()['schema_version']==SCHEMA_VERSION==14
    assert db.integrity()['integrity']=='ok'
    assert payments(db)[0]['kind']=='payment'
    assert sum_by_currency(payments(db))=={'EUR':100}
    assert db.provider_ip_fee('Cloud','EUR') is None
    db.set_provider_ip_fee('Cloud','EUR',250)
    assert record(db,sid)
    assert len(payments(Database(path)))==2


def test_provider_rename_and_archive(tmp_path):
    db=Database(tmp_path/'db'); sid=add(db)
    db.set_provider_ip_fee('Cloud','EUR',250)
    db.set_provider_ip_fee('Cloud','USD',800)
    db.set_provider_ip_fee('New','EUR',400)
    db.rename_provider('Cloud','New')
    assert db.provider_ip_fee('Cloud','EUR') is None
    assert db.provider_ip_fee('New','EUR')==400
    assert db.provider_ip_fee('New','USD')==800
    with pytest.raises(ValueError): record(db,sid)
    assert record(db,sid,'new',400,host='New')
    with db.conn() as c:
        c.execute("UPDATE servers SET archived_at='2026-01-01' WHERE id=?",(sid,))
    with pytest.raises(ValueError): record(db,sid,'archived',400,host='New')


def test_telegram_flow_without_sdk(tmp_path):
    import ast
    import asyncio
    from decimal import InvalidOperation
    from html import escape
    from types import SimpleNamespace
    from uuid import uuid4
    from app.billing import money, parse_amount_minor

    class State:
        def __init__(self): self.data = {}
        async def clear(self): self.data.clear()
        async def update_data(self, **kw): self.data.update(kw)
        async def get_data(self): return dict(self.data)
        async def set_state(self, value): self.name = value

    class Msg:
        text = ''
        async def edit_text(self, text, **kw): self.output, self.markup = text, kw.get('reply_markup')
        async def answer(self, text, **kw): await self.edit_text(text, **kw)

    class Q:
        def __init__(self, data): self.data, self.message, self.answers = data, Msg(), []
        async def answer(self, *args, **kw): self.answers.append((args, kw))

    db=Database(tmp_path/'db'); sid=add(db,balance=1000)
    scope=dict(CallbackQuery=Q, FSMContext=State, Message=Msg, uuid4=uuid4,
               InvalidOperation=InvalidOperation, money=money, parse_amount_minor=parse_amount_minor,
               e=lambda _, slot: slot, h=lambda s: escape(str(s)),
               button=lambda _, slot, label, callback, **kw: (label, callback), kb=lambda rows: rows,
               cancel_keyboard=lambda _: [], dictionaries_keyboard=lambda _: [], back_main=lambda _: [],
               server_buttons=lambda *a, **k: [],
               ProviderIpFeeInput=SimpleNamespace(waiting='fee'), IpChangeConfirm=SimpleNamespace(waiting='confirm'))
    tree=ast.parse((Path(__file__).parents[1]/'app/handlers.py').read_text())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BotHandlers')
    methods=[n for n in cls.body if isinstance(n,ast.AsyncFunctionDef) and n.name in {
        'provider_ip_fee_start','provider_ip_fee_input','ip_change_open','ip_change_confirm','ip_change_cancel'}]
    exec(compile(ast.fix_missing_locations(ast.Module(body=methods,type_ignores=[])), '<handlers>', 'exec'),scope)
    async def card(srv, emojis): return srv['name']
    handler=SimpleNamespace(db=db,emojis={},_server_card=card)
    state=State()
    async def exercise():
        q=Q(f'ipchange:open:{sid}')
        await scope['ip_change_open'](handler,q,state)
        assert 'Сначала задайте' in q.answers[-1][0][0]
        q=Q(f'ipfee:edit:{sid}')
        await scope['provider_ip_fee_start'](handler,q,state)
        assert 'не задана' in q.message.output
        m=Msg(); m.text='NaN'; await scope['provider_ip_fee_input'](handler,m,state)
        assert 'корректную' in m.output
        m.text='2,50'; await scope['provider_ip_fee_input'](handler,m,state)
        assert db.provider_ip_fee('Cloud','EUR')==250
        q=Q(f'ipchange:open:{sid}'); await scope['ip_change_open'](handler,q,state)
        buttons=[b for row in q.message.markup for b in row]
        assert all(len(b[1].encode())<=64 for b in buttons)
        assert [b[0] for b in buttons]==['Списать с баланса','Оплачено отдельно','Отмена']
        await scope['ip_change_cancel'](handler,Q(buttons[-1][1]),state)
        assert not payments(db)
        q=Q(f'ipchange:open:{sid}'); await scope['ip_change_open'](handler,q,state)
        confirm=Q(q.message.markup[0][0][1]); await scope['ip_change_confirm'](handler,confirm,state)
        assert 'Смена IP записана' in confirm.message.output
        await scope['ip_change_confirm'](handler,confirm,state)
        assert len(payments(db))==1
        assert db.provider_balance('Cloud','EUR')['remaining_minor']==750
    asyncio.run(exercise())
