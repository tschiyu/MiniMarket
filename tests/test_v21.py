"""V2.1: deterministic budget, provider cooldown, demand and diagnostics tests."""
import io
import tempfile
import tkinter as tk
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from unittest.mock import patch, Mock
import mini_market as mm
import market_policy as mp


class V21PolicyTest(unittest.TestCase):
    def setUp(self):
        self.clock=Mock(return_value=1000.0)
        self.budget=mp.MarketBudget(60,self.clock)
        p=patch.object(mm,'MARKET_BUDGET',self.budget); p.start(); self.addCleanup(p.stop)

    def test_rolling_window_concurrent_limit(self):
        self.budget.configure(10)
        def attempt(i):
            try: self.budget.admit('Fugle','quote' if i%2 else 'candles'); return True
            except mp.RequestBlocked: return False
        with ThreadPoolExecutor(max_workers=16) as pool: self.assertEqual(sum(pool.map(attempt,range(100))),10)
        d=self.budget.snapshot(); self.assertEqual(d['used'],10); self.assertEqual(d['quotes']+d['candles'],10); self.assertEqual(d['blocked']['Fugle'],90)
        self.clock.return_value=1059.99; self.assertFalse(attempt(0)); self.clock.return_value=1060; self.assertTrue(attempt(0)); self.assertEqual(self.budget.snapshot()['used'],1)

    def test_limit_change_does_not_reset_history(self):
        for _ in range(3): self.budget.admit('Fugle')
        self.budget.configure(2)
        with self.assertRaises(mp.RequestBlocked): self.budget.admit('Fugle')
        self.budget.configure(4); self.budget.admit('Fugle'); self.assertEqual(self.budget.snapshot()['used'],4)
        for bad in (0,2001,True,'60'):
            with self.assertRaises(ValueError): self.budget.configure(bad)
        self.assertEqual(mm.normalize_config({'items':[]})['fugle_limit'],60)
        self.assertEqual(mm.normalize_config({'items':[],'fugle_limit':600})['fugle_limit'],600)

    def test_retry_counted_at_network_boundary(self):
        url='https://api.fugle.tw/marketdata/v1.0/stock/intraday/quote/2330'
        with patch.object(mm,'urlopen',side_effect=[URLError('offline'),io.BytesIO(b'{"ok":true}')]) as net,patch.object(mm.maint.time,'sleep'):
            self.assertEqual(mm.data_request(url,{'X-API-KEY':'secret'}),{'ok':True}); self.assertEqual(net.call_count,2)
        self.assertEqual(self.budget.snapshot()['used'],2)
        self.budget.configure(3)
        with patch.object(mm,'urlopen',side_effect=URLError('offline')) as net,patch.object(mm.maint.time,'sleep'):
            with self.assertRaises(mp.RequestBlocked): mm.data_request(url)
            self.assertEqual(net.call_count,1)
        self.assertEqual(self.budget.snapshot()['used'],3)

    def test_cooldown_isolated_and_retry_after(self):
        url='https://api.fugle.tw/marketdata/v1.0/futopt/intraday/quote/TXF1%21'
        with patch.object(mm,'urlopen',side_effect=HTTPError(url,429,'secret',{'Retry-After':'120'},None)) as net:
            with self.assertRaises(HTTPError): mm.data_request(url)
            with self.assertRaises(mp.RequestBlocked): mm.data_request(url)
            self.assertEqual(net.call_count,1)
        self.assertEqual(self.budget.snapshot()['cooldown']['Fugle'],120)
        self.budget.admit('Yahoo'); self.assertEqual(self.budget.snapshot()['used'],1)
        self.clock.return_value=1120; self.budget.admit('Fugle'); self.assertEqual(self.budget.snapshot()['used'],1)
        self.assertEqual(mp.retry_after({'Retry-After':'Thu, 01 Jan 1970 00:02:00 GMT'},0),120)
        self.assertEqual(mp.retry_after({}),60)
        self.assertNotIn('secret',str(self.budget.snapshot()))

    def test_probe_and_candles_share_budget(self):
        self.budget.configure(2)
        with patch.object(mm,'urlopen',side_effect=[io.BytesIO(b'{"symbol":"2330","lastPrice":100}'),io.BytesIO(b'{}')]) as net:
            self.assertTrue(mm.probe_fugle_key('secret')[0]); mm.data_request('https://api.fugle.tw/marketdata/v1.0/stock/intraday/candles/2330')
            ok,reason=mm.probe_fugle_key('secret'); self.assertFalse(ok); self.assertIn('額度已滿',reason); self.assertEqual(net.call_count,2)
        d=self.budget.snapshot(); self.assertEqual((d['quotes'],d['candles']),(1,1))

    def test_fallback_reason_and_no_yahoo_for_futures(self):
        err=HTTPError('https://example.test',403,'secret',{},None)
        with patch.object(mm,'fugle',side_effect=err),patch.object(mm,'yahoo',return_value={'source':'Yahoo 未保證'}) as y:
            q=mm.fetch(['TW','2330','台積電'],'secret',False); self.assertIn('403',q['fallback_reason']); self.assertNotIn('secret',str(q)); self.assertEqual(y.call_count,1)
            with self.assertRaises(HTTPError): mm.fetch(['FUT','TXF1!','台指期'],'secret',False)
            self.assertEqual(y.call_count,1)
        with patch.object(mm,'fugle',side_effect=err),patch.object(mm,'yahoo',side_effect=URLError('secret')):
            with self.assertRaisesRegex(ValueError,'Fugle：HTTP 403.*Yahoo：連線') as ctx: mm.fetch(['TW','2330','台積電'],'secret',False)
            self.assertNotIn('secret',str(ctx.exception))

    def test_quote_first_and_chart_only_on_demand(self):
        items=[['TW','2330','台積電'],['TW','6202','盛群'],['FUT','TXF1!','期貨']]
        events=[]
        def fetch(i,key,need_series):
            self.assertFalse(need_series); events.append(('quote',i[1])); return {'source':'Fugle 台股','price':100}
        def chart(q,root,sym,key): events.append(('chart',sym)); return dict(q,series=[(1,100)])
        with patch.object(mm,'fetch',side_effect=fetch),patch.object(mm,'attach_fugle_series',side_effect=chart):
            rows=mm.batch_quotes(items,'secret',{mm.item_identity(items[1])})
        self.assertEqual([x[0] for x in events],['quote']*3+['chart']); self.assertEqual(events[-1],('chart','6202')); self.assertEqual(rows[1][1]['series'],[(1,100)])

    def test_fugle_quote_only_and_demand_modes(self):
        q={'date':'2026-12-05','symbol':'2330','lastPrice':100,'lastTrade':{'time':1796440000000000}}
        with patch.object(mm,'data_request',return_value=q) as r:
            value=mm.fugle('TW','2330','key',need_series=False); self.assertEqual(r.call_count,1); self.assertEqual(value['series'],[])
        cfg=mm.default_config(); item=cfg['items'][0]; off=['TW','6202','盛群']
        self.assertTrue(mm.needs_chart(cfg,False,item)); self.assertFalse(mm.needs_chart(cfg,True,item)); self.assertFalse(mm.needs_chart(cfg,False,off))
        cfg['columns']['mini']=mm.preset_columns('mini','compact'); self.assertFalse(mm.needs_chart(cfg,False,item))
        for mode in ('tiny','ticker'):
            cfg['mode']=mode; self.assertFalse(mm.needs_chart(cfg,False,item))

    def test_yahoo_throttle_does_not_try_second_suffix(self):
        with patch.object(mm,'data_request',side_effect=HTTPError('https://example.test',429,'',{},None)) as net:
            with self.assertRaises(HTTPError): mm.yahoo('TW','2330')
            self.assertEqual(net.call_count,1)
        self.assertIn('可能延遲',mp.quote_age(0,3600)); self.assertIn('未來',mp.quote_age(200,100)); self.assertEqual(mp.quote_age(None,100),'時間未知')


class V21GuiTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        for obj,key,val in ((mm,'CONFIG',Path(d.name)/'settings.json'),(mm.App,'refresh',lambda self:None),(mm,'MARKET_BUDGET',mp.MarketBudget())):
            p=patch.object(obj,key,val); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.addCleanup(self.app.close); self.root.update()

    def test_live_diagnostics_and_saved_limit(self):
        a=self.app; i=a.cfg['items'][0]; a.quotes[tuple(i[:2])]=dict(source='Yahoo 未保證',fallback_reason='HTTP 429 服務限流',ts=1,price=100)
        w=a.market_status(); self.root.update(); self.assertIs(a.market_status(),w)
        from tests.test_v20 import children
        from tkinter import ttk
        tree=next(x for x in children(w) if isinstance(x,ttk.Treeview))
        values=tree.item(tree.get_children()[0],'values'); self.assertIn('Yahoo',values[1]); self.assertIn('429',values[3]); self.assertIn('可能延遲',values[2]); w.destroy()
        w=a.settings(); self.root.update(); box=next(x for x in children(w) if isinstance(x,ttk.Combobox) and str(x.cget('values')).find('1400')>=0); box.set('600')
        next(x for x in children(w) if isinstance(x,tk.Button) and x.cget('text')=='套用額度').invoke()
        self.assertEqual(mm.load_config()['fugle_limit'],600); self.assertEqual(mm.MARKET_BUDGET.snapshot()['limit'],600); w.destroy()
