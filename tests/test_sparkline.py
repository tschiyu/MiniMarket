import tempfile
import tkinter as tk
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import mini_market as mm


def ts(day, hour, minute=0):
    return datetime(2026,12,day,hour,minute,tzinfo=mm.TZ).timestamp()


class SeriesTest(unittest.TestCase):
    def setUp(self):
        mm._candle_cache.clear()
        self.addCleanup(mm._candle_cache.clear)

    def test_yahoo_missing_unsorted_duplicate_and_future(self):
        d={'chart':{'result':[{'meta':{'regularMarketPrice':105,'chartPreviousClose':100,'regularMarketTime':ts(3,10),'regularMarketDayHigh':110,'regularMarketDayLow':98,'gmtoffset':28800},'timestamp':[ts(3,9,5),ts(2,13),ts(3,9),ts(3,9,10),ts(3,9,5),ts(3,10,5)],'indicators':{'quote':[{'close':[101,99,100,None,102,999]}]}}]}}
        q=mm.yahoo_parse(d,'TW')
        self.assertEqual(q['series'],[(ts(3,9),100),(ts(3,9,5),102)])
        self.assertEqual((q['high'],q['low']),(110,98))

    def test_yahoo_no_series_does_not_invent_high_low(self):
        q=mm.yahoo_parse({'chart':{'result':[{'meta':{'regularMarketPrice':105,'regularMarketTime':ts(3,10)}}]}},'US')
        self.assertEqual(q['series'],[]); self.assertIsNone(q['high']); self.assertIsNone(q['low'])

    def test_fugle_night_cross_midnight_and_session_date(self):
        q=mm.fugle_parse({'date':'2026-12-02','symbol':'TXF202612','lastPrice':100,'lastTrade':{'time':ts(3,2)*1e6}},'夜盤')
        data={'date':'2026-12-02','symbol':'TXF202612','data':[{'date':'2026-12-03T01:55:00+08:00','close':100},{'date':'2026-12-02T15:00:00+08:00','close':99},{'date':'2026-12-03T02:05:00+08:00','close':101},{'date':'invalid','close':102}]}
        self.assertEqual(mm.fugle_series(data,q),[(ts(2,15),99),(ts(3,1,55),100)])
        self.assertEqual(mm.fugle_series(dict(data,date='2026-12-03'),q),[])
        self.assertEqual(mm.fugle_series(dict(data,symbol='OTHER'),q),[])

    def test_fugle_candle_failure_preserves_quote(self):
        quote={'date':'2026-12-03','symbol':'2330','lastPrice':100,'highPrice':101,'lowPrice':97,'lastTrade':{'time':ts(3,10)*1e6}}
        with patch.object(mm,'data_request',side_effect=[quote,OSError('offline')]):
            q=mm.fetch(['TW','2330','台積電'],'mock')
        self.assertEqual((q['price'],q['high'],q['low']),(100,101,97)); self.assertEqual(q['series'],[]); self.assertEqual(q['series_status'],'分時查詢失敗')

    def test_fugle_uses_latest_session_and_caches(self):
        day={'date':'2026-12-02','symbol':'TXF202612','lastPrice':99,'lastTrade':{'time':ts(2,13)*1e6}}
        night={'date':'2026-12-02','symbol':'TXF202612','lastPrice':100,'lastTrade':{'time':ts(3,2)*1e6}}
        bars={'date':'2026-12-02','symbol':'TXF202612','data':[{'date':'2026-12-03T01:55:00+08:00','close':100}]}
        with patch.object(mm,'data_request',side_effect=[day,night,bars,day,night]) as req:
            a=mm.fugle('FUT','TXF1!','mock'); b=mm.fugle('FUT','TXF1!','mock')
            self.assertEqual(a['series'],b['series']); self.assertEqual(len(a['series']),1); self.assertEqual(req.call_count,5)
            self.assertIn('/futopt/intraday/candles/TXF1%21?timeframe=5&session=afterhours',req.call_args_list[2].args[0])
        with patch.object(mm,'time') as clock, patch.object(mm,'data_request',return_value=bars) as req:
            clock.monotonic.return_value=next(iter(mm._candle_cache.values()))[0]+61
            mm.attach_fugle_series(a,'futopt','TXF1!','mock'); req.assert_called_once()


class SparklineGUI(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        p=patch.object(mm,'CONFIG',Path(d.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',lambda self:None); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.addCleanup(self.app.close)
        self.q=mm.result(104,4,4,ts(3,10),'mock'); self.q.update(high=108,low=98,previous=100,series=[(ts(3,9),99),(ts(3,9,5),104)],series_status='5 分 K')

    def test_draw_chart_reference_mono_single_flat_missing(self):
        c=tk.Canvas(self.root,width=68,height=29)
        mm.paint_sparkline(c,self.q); self.assertEqual(c.itemcget(c.find_withtag('series')[0],'fill'),mm.RED); self.assertTrue(c.find_withtag('reference'))
        mm.paint_sparkline(c,self.q,True); self.assertEqual(c.itemcget(c.find_withtag('series')[0],'fill'),mm.FG)
        mm.paint_sparkline(c,dict(self.q,series=[(1,100)])); self.assertEqual(c.type(c.find_withtag('series')[0]),'oval')
        mm.paint_sparkline(c,dict(self.q,series=[(1,100),(2,100)])); self.assertTrue(c.find_withtag('series'))
        mm.paint_sparkline(c,None); self.assertTrue(c.find_withtag('missing')); self.assertFalse(c.find_withtag('series')); c.destroy()

    def test_rows_and_preview(self):
        a=self.app; a.quotes[tuple(a.cfg['items'][0][:2])]=self.q; a.draw()
        for mode in ('mini','full'):
            a.set_mode(mode); self.root.update(); row=a.row_widgets[0]['widgets']; c=next(w for w in row if isinstance(w,tk.Canvas))
            self.assertTrue(c.find_withtag('series')); self.assertTrue(any(w.cget('text')=='108\n98' for w in row if isinstance(w,tk.Label)))
            a.set_row_hover(0); self.assertEqual(a.row_widgets[0]['delete'].cget('text'),'×')
        w=a.search(); w.selected=a.cfg['items'][0]; w.paint(self.q); self.assertTrue(w.spark.find_withtag('series')); self.assertEqual(w.cells['high'].cget('text'),'108'); w.close()
        a.set_mode('tiny'); self.assertFalse(a.row_widgets); a.set_mode('ticker'); self.assertIsNotNone(a.ticker_canvas)

if __name__=='__main__': unittest.main()
