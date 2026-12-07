"""V2.3 policy, fake transport, incremental quote and Tk integration tests."""
import json
import tempfile
import threading
import time
import tkinter as tk
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, Mock
import mini_market as mm
import realtime as rt

REAL_REFRESH=mm.App.refresh


class RealtimePolicyTest(unittest.TestCase):
    def test_sessions_tw_and_friday_night(self):
        def t(s): return datetime.fromisoformat(s+'+08:00')
        self.assertTrue(rt.session('TW',t('2026-12-04T09:00'))[1])
        self.assertFalse(rt.session('TW',t('2026-12-05T09:00'))[1])
        self.assertEqual(rt.session('FUT',t('2026-12-05T04:59')),('期貨夜盤',True))
        self.assertFalse(rt.session('FUT',t('2026-12-06T03:00'))[1])
        self.assertFalse(rt.session('FUT',t('2026-12-07T03:00'))[1])
        self.assertEqual(rt.session('FUT',t('2026-12-07T08:45')),('期貨日盤',True))
        self.assertFalse(rt.session('FUT',t('2026-12-07T14:00'))[1])
    def test_us_dst(self):
        for date,openhour in [('2026-07-06',13),('2026-12-07',14)]:
            self.assertTrue(rt.session('US',datetime.fromisoformat(f'{date}T{openhour}:30+00:00'))[1])
            self.assertFalse(rt.session('US',datetime.fromisoformat(f'{date}T{openhour}:29+00:00'))[1])
    def test_interval_and_migration(self):
        dt=datetime.fromisoformat('2026-12-05T10:00+08:00')
        self.assertEqual(rt.rest_interval('TW',30,True,300,False,dt),300)
        self.assertEqual(rt.rest_interval('TW',30,False,300,True,dt),120)
        self.assertEqual(rt.rest_interval('TW',600,True,300,False,dt),600)
        c=mm.normalize_config({'items':[],'stream_limit':999,'stream_mode':'invalid','closed_interval':1})
        self.assertEqual((c['stream_limit'],c['stream_mode'],c['closed_interval']),(300,'rest',60))
    def test_subscription_budget(self):
        items=[['TW','^TWII','index'],['TW','2330.TW','A'],['TW','2330','A'],['US','NVDA','US'],['FUT','TXF1!','F'],['TW','0050','B'],['TW','6488.TWO','C']]
        self.assertEqual(rt.stream_symbols(items,2),('0050','2330'))
    def test_packet_filter(self):
        d={'symbol':'2330','lastTrade':{'time':1},'lastPrice':100}
        m={'event':'data','channel':'aggregates','data':d}
        self.assertEqual(rt.packet(m,('2330',)),d)
        self.assertIsNone(rt.packet(m,('0050',)))
        self.assertIsNone(rt.packet(dict(m,data=dict(d,isTrial=True)),('2330',)))
        self.assertIsNone(rt.packet(dict(m,channel='books'),('2330',)))
    def test_mock_transport_auth_subscribe_data_and_error(self):
        messages=[{'event':'authenticated'},{'event':'data','channel':'aggregates','data':{'symbol':'2330','lastTrade':{'time':1},'lastPrice':100}},{'event':'error','data':{'message':'dummy-secret'}}]
        sock=Mock(); sock.recv.side_effect=[json.dumps(m) for m in messages]
        st=rt.StockStream(connector=Mock(return_value=sock)); st._run(1,'dummy-secret',('2330',),threading.Event())
        sent=[json.loads(c.args[0]) for c in sock.send.call_args_list]
        self.assertEqual(sent,[{'event':'auth','data':{'apikey':'dummy-secret'}},{'event':'subscribe','data':{'channel':'aggregates','symbol':'2330'}}])
        events=list(st.events.queue); self.assertEqual([e[1] for e in events],['status','quote','failure','ended']); self.assertNotIn('dummy-secret',str(events)); sock.close.assert_called_once()
    def test_backoff_and_stale_generation(self):
        clock=Mock(return_value=100.); st=rt.StockStream(clock=clock); st.token=2
        self.assertFalse(st.handle(1,'quote',{})); st.handle(2,'ended',None); self.assertEqual(st.retry_at,105)
        st.handle(2,'ended',None); self.assertEqual(st.retry_at,110)
        st.mark_quote('2330'); self.assertEqual(st.failures,0); st.close(); self.assertFalse(st.handle(2,'quote',{}))
    def test_incremental_before_slow_quote_and_chart(self):
        ready=threading.Event(); seen=[]; items=[['TW','2330','A'],['TW','0050','B']]
        def fetch(i,key,need_series):
            if i[1]=='0050':
                if not ready.wait(2): raise RuntimeError('first quote was not emitted')
            return {'source':'Fugle 台股','price':100,'series':[]}
        def on_quote(row): seen.append(('quote',row[0][1])); ready.set()
        def chart(q,*args): return dict(q,series=[(1,100)])
        with patch.object(mm,'fetch',side_effect=fetch),patch.object(mm,'attach_fugle_series',side_effect=chart):
            rows=mm.batch_quotes(items,'k',{mm.item_identity(items[0])},on_quote,lambda r:seen.append(('chart',r[0][1])))
        self.assertEqual(seen,[('quote','2330'),('quote','0050'),('chart','2330')]); self.assertEqual(rows[0][1]['series'],[(1,100)])


class RealtimeGuiTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        for obj,k,v in [(mm,'CONFIG',Path(d.name)/'settings.json'),(mm.App,'refresh',lambda self,**kw:None)]:
            p=patch.object(obj,k,v); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.addCleanup(self.app.close); self.root.update()
    def test_quote_alert_before_chart_and_done(self):
        a=self.app; now=time.time(); k=('TW','2330'); rule=a.add_alert(['TW','2330','A'],'above',100,now-30)
        q=mm.result(105,5,5,now-1,'Fugle 台股'); q.update(session='台股',session_date='2026-12-05',symbol='2330')
        a.busy=True
        with patch.object(a,'notify_alerts') as notify:
            a.messages.put((a.generation,'quote',[(k,q,None)])); a.drain(); self.assertTrue(a.busy); self.assertEqual(rule['status'],'fired'); notify.assert_called_once()
        a.messages.put((a.generation,'chart',[(k,dict(q,series=[(now-2,104)]),None)])); a.drain(); self.assertEqual(a.quotes[k]['series'],[(now-2,104)])
        a.messages.put((a.generation,'done',[])); a.drain(); self.assertFalse(a.busy); self.assertEqual(a.failed_batches,0)
    def test_stream_stale_rest_and_chart_merge(self):
        a=self.app; now=time.time(); k=('TW','2330'); q=mm.result(110,10,10,now,'Fugle 台股 WebSocket'); q.update(session='台股',session_date='2026-12-05',symbol='2330')
        a.accept_quotes([(k,q,None)],stream=True)
        older=dict(q,price=100,ts=now-5,source='Fugle 台股',series=[(now-10,99)])
        a.accept_quotes([(k,older,None)]); a.accept_chart([(k,older,None)])
        self.assertEqual(a.quotes[k]['price'],110); self.assertEqual(a.quotes[k]['series'],[(now-10,99)])
        a.accept_chart([(k,dict(older,session_date='2026-12-04',series=[]),None)]); self.assertTrue(a.quotes[k]['series'])
    def test_stale_generation_partial_not_accepted(self):
        a=self.app; a.busy=True; a.generation+=1; a.messages.put((a.generation-1,'quote',[(('TW','2330'),mm.result(10,0,0,time.time(),'test'),None)])); a.drain(); self.assertNotIn(('TW','2330'),a.quotes); self.assertTrue(a.busy)
    def test_strategy_dialog_persistence(self):
        from tkinter import ttk
        a=self.app; w=a.realtime_settings(); self.root.update(); boxes=[x for x in w.winfo_children() if isinstance(x,ttk.Combobox)]; boxes[0].set('10'); boxes[1].set('120')
        next(x for x in w.winfo_children() if isinstance(x,ttk.Radiobutton) and x.cget('value')=='auto').invoke()
        next(x for x in w.winfo_children() if isinstance(x,tk.Button) and x.cget('text')=='套用').invoke()
        c=mm.load_config(); self.assertEqual((c['stream_mode'],c['stream_limit'],c['closed_interval']),('auto',10,120))

    def test_stream_message_updates_quote_and_no_stale_replacement(self):
        a=self.app; now=time.time(); a.stream.desired=('dummy',('2330',)); token=a.stream.token
        payload={'symbol':'2330','date':'2026-12-05','lastPrice':110,'lastTrade':{'price':110,'time':int(now*1000000)},'previousClose':100}
        with patch.object(a,'sync_stream'):
            a.stream.events.put((token,'quote',payload)); a.drain()
            self.assertEqual(a.quotes[('TW','2330')]['source'],'Fugle 台股 WebSocket')
            self.assertEqual(a.quotes[('TW','2330')]['price'],110)
            a.stream.events.put((token-1,'quote',dict(payload,lastPrice=120))); a.drain()
            self.assertEqual(a.quotes[('TW','2330')]['price'],110)
        with patch.object(a.stream,'is_fresh',return_value=True):
            old=a.quotes[('TW','2330')]; q=dict(old,source='Yahoo 延遲',price=99)
            a.accept_quotes([(('TW','2330'),q,None)]); self.assertEqual(a.quotes[('TW','2330')],old)

    def test_closed_schedule_skips_recent_items_but_f5_forces(self):
        a=self.app; a.cfg['items']=[['TW','2330','A']]; a.cfg['slow_closed']=True
        a.rest_attempts[('TW','2330')]=time.monotonic()-31
        with patch.object(rt,'session',return_value=('一般盤外',False)),patch.object(mm.threading,'Thread') as worker:
            REAL_REFRESH(a,scheduled=True); self.assertFalse(worker.called)
            REAL_REFRESH(a); self.assertTrue(worker.called); self.assertTrue(a.busy)
