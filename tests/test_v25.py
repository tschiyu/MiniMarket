"""V2.5 resource metrics, concurrent sharing, incremental widgets, and diagnostics."""
import io
import json
import queue
import tempfile
import threading
import time
import tkinter as tk
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch
import mini_market as mm
import performance as p
import market_policy as mp


class PerformancePolicyTest(unittest.TestCase):
    def test_concurrent_identical_requests_share_but_copy(self):
        metrics=p.Metrics(); broker=p.Inflight(metrics); started=threading.Event(); release=threading.Event()
        def work():
            started.set(); self.assertTrue(release.wait(3)); return {'rows':[1]}
        action=Mock(side_effect=work)
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(broker.run,'https://example.test/quote',{'X-API-KEY':'private'},action); self.assertTrue(started.wait(2))
            b=pool.submit(broker.run,'https://example.test/quote',{'X-API-KEY':'private'},action)
            try:
                until=time.monotonic()+2
                while metrics.snapshot()['counts']['rest_shared']<1 and time.monotonic()<until: time.sleep(.005)
                self.assertEqual(metrics.snapshot()['counts']['rest_shared'],1)
            finally: release.set()
            aa=a.result(); bb=b.result(); aa['rows'].append(2); self.assertEqual(bb,{'rows':[1]})
        self.assertEqual(action.call_count,1); self.assertFalse(broker.pending)
        broker.run('https://example.test/quote',{'X-API-KEY':'private'},action); self.assertEqual(action.call_count,2)

    def test_different_keys_never_share(self):
        broker=p.Inflight(p.Metrics()); release=threading.Event(); ready=threading.Event()
        def a(): ready.set(); release.wait(2); return 'a'
        with ThreadPoolExecutor(max_workers=2) as pool:
            x=pool.submit(broker.run,'url',{'X-API-KEY':'one'},a); self.assertTrue(ready.wait(1))
            y=pool.submit(broker.run,'url',{'X-API-KEY':'two'},lambda:'b')
            try: self.assertEqual(y.result(timeout=1),'b')
            finally: release.set()
            self.assertEqual(x.result(),'a')

    def test_failure_does_not_poison_future_requests(self):
        broker=p.Inflight(p.Metrics())
        with self.assertRaises(ValueError): broker.run('url',{},Mock(side_effect=ValueError('private')))
        self.assertFalse(broker.pending); self.assertEqual(broker.run('url',{},lambda:123),123)

    def test_request_metrics_count_actual_attempts(self):
        from urllib.error import URLError
        metrics=p.Metrics(); budget=mp.MarketBudget(2); url='https://api.fugle.tw/marketdata/v1.0/stock/intraday/quote/2330'
        with patch.object(p,'METRICS',metrics),patch.object(p,'INFLIGHT',p.Inflight(metrics)),patch.object(mm,'MARKET_BUDGET',budget),patch.object(mm,'urlopen',side_effect=[URLError('private'),io.BytesIO(b'{"x":1}')]) as net,patch.object(mm.maint.time,'sleep'):
            self.assertEqual(mm.data_request(url),{'x':1}); self.assertEqual(net.call_count,2)
            with self.assertRaises(mp.RequestBlocked): mm.data_request(url)
        d=metrics.snapshot(); n=d['counts']; self.assertEqual((n['rest_attempts'],n['rest_failure'],n['rest_success'],n['rest_blocked']),(2,1,1,1)); self.assertEqual(d['latency']['Fugle']['samples'],2)

    def test_bounded_metrics_p95(self):
        m=p.Metrics()
        for i in range(1000): m.request('Yahoo',i/1000,True)
        d=m.snapshot(); self.assertEqual(d['counts']['rest_attempts'],1000); self.assertEqual(d['latency']['Yahoo']['samples'],256); self.assertEqual(d['latency']['Yahoo']['p95_ms'],987.)

    def test_cpu_sampling_and_bounded_history(self):
        t=[0.,0.]; s=p.ProcessSampler(lambda:t[0],lambda:t[1],lambda:64*1048576)
        self.assertIsNone(s.sample()['cpu_pct'])
        for i in range(150): t[0]+=5; t[1]+=.5; v=s.sample()
        self.assertEqual((v['cpu_pct'],v['rss_mib'],v['peak_cpu_pct']),(10.,64.,10.)); self.assertEqual(len(s.history),120)

    def test_native_process_memory(self):
        if mm.sys.platform.startswith('linux') or mm.sys.platform=='win32': self.assertGreater(p.working_set(),0)

    def test_pump_cadence(self):
        self.assertEqual(p.pump_delay(False,False,False,True),500); self.assertEqual(p.pump_delay(False,False,False),350)
        self.assertEqual(p.pump_delay(True,False,False,True),150); self.assertEqual(p.pump_delay(False,True,False,True),150); self.assertEqual(p.pump_delay(False,False,True,True),15)

    def test_report_numeric_allowlist(self):
        report=p.diagnostic_report('2.5.0',p.Metrics(),{'cpu_pct':1.2,'rss_mib':64,'secret':'private','peak_cpu_pct':'private'},monitor_count=5,queue_depth=0,stream_depth=0,subscription_count=2,budget_used=5,budget_limit=60,hidden=True)
        self.assertEqual(report['process']['cpu_pct'],1.2); self.assertIsNone(report['process']['peak_cpu_pct']); self.assertNotIn('private',json.dumps(report)); self.assertNotIn('secret',json.dumps(report))


class PerformanceGuiTest(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        for obj,key,val in [(mm,'CONFIG',Path(self.d.name)/'settings.json'),(mm.App,'refresh',lambda self,**kw:None),(p,'METRICS',p.Metrics())]:
            patcher=patch.object(obj,key,val); patcher.start(); self.addCleanup(patcher.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.addCleanup(self.app.close); self.root.update()

    def test_reuses_rows_on_quote_and_duplicate(self):
        a=self.app; widgets=a.row_widgets[0]['widgets'][:]; counts=p.METRICS.snapshot()['counts']; key=tuple(a.cfg['items'][0][:2]); a.quotes[key]=mm.result(101,1,1,time.time(),'mock'); a.draw(); self.root.update()
        self.assertEqual(widgets,a.row_widgets[0]['widgets']); self.assertTrue(any(isinstance(w,tk.Label) and w.cget('text')=='101' for w in widgets)); after=p.METRICS.snapshot()['counts']; self.assertEqual(after['draw_rebuilds'],counts['draw_rebuilds']); self.assertEqual(after['draw_updates'],counts['draw_updates']+1)
        a.draw(); self.assertEqual(p.METRICS.snapshot()['counts']['draw_skipped'],after['draw_skipped']+1)

    def test_only_changed_spark_paints_and_hover_preserved(self):
        a=self.app; a.set_row_hover(0); key=tuple(a.cfg['items'][0][:2]); q=mm.result(101,1,1,time.time(),'mock'); a.quotes[key]=q
        with patch.object(mm,'paint_sparkline',wraps=mm.paint_sparkline) as paint:
            a.draw(); self.assertEqual(paint.call_count,0); self.assertEqual(a.row_widgets[0]['delete'].cget('text'),'×'); q['series']=[(1,101),(2,102)]; a.draw(); self.assertEqual(paint.call_count,1); a.draw(); self.assertEqual(paint.call_count,1)

    def test_offscreen_quote_does_not_rebuild(self):
        a=self.app; before=p.METRICS.snapshot()['counts']['draw_rebuilds']; a.quotes[('US','UNLISTED')]=mm.result(101,1,1,time.time(),'mock'); a.draw(); self.assertEqual(p.METRICS.snapshot()['counts']['draw_rebuilds'],before)

    def test_ticker_skips_same_content(self):
        a=self.app; a.set_mode('ticker'); self.root.update(); a.draw(); before=p.METRICS.snapshot()['counts']['ticker_rebuilds']; ids=a.ticker_canvas.find_all(); a.draw(); self.assertEqual(a.ticker_canvas.find_all(),ids); self.assertEqual(p.METRICS.snapshot()['counts']['ticker_rebuilds'],before)
        a.quotes[tuple(a.cfg['items'][0][:2])]=mm.result(100,1,1,time.time(),'mock'); a.draw(); self.assertGreater(p.METRICS.snapshot()['counts']['ticker_rebuilds'],before)

    def test_export_and_close_diagnostics(self):
        a=self.app; a.key='private-test-key'; w=a.performance_status(); self.root.update(); self.assertIs(a.performance_status(),w)
        path=Path(self.d.name)/'report.json'
        with patch.object(mm.filedialog,'asksaveasfilename',return_value=str(path)):
            button=next(b for frame in w.winfo_children() if isinstance(frame,tk.Frame) for b in frame.winfo_children() if isinstance(b,tk.Button) and b.cget('text')=='匯出診斷報告'); button.invoke()
        raw=path.read_text(); self.assertNotIn('private-test-key',raw); self.assertNotIn('2330',raw); self.assertEqual(json.loads(raw)['version'],mm.maint.VERSION); w.destroy(); self.root.update()

    def test_bounded_rest_pump_no_dropped_events(self):
        a=self.app; a.busy=True
        for _ in range(300): a.messages.put((a.generation-1,'quote',[]))
        a.drain(); self.assertEqual(a.messages.qsize(),44); a.drain(); self.assertTrue(a.messages.empty()); self.assertTrue(a.busy)
