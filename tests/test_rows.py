import unittest, tempfile, tkinter as tk
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import mini_market as mm

class QuoteTimeTest(unittest.TestCase):
    def test_timestamp_distinguishes_previous_day_and_missing(self):
        now=datetime(2026,12,3,14,0,tzinfo=mm.TZ)
        today=datetime(2026,12,3,13,31,tzinfo=mm.TZ).timestamp()
        old=datetime(2026,12,2,13,30,tzinfo=mm.TZ).timestamp()
        self.assertEqual(mm.quote_time(today,now=now),'13:31')
        self.assertEqual(mm.quote_time(old,now=now),'12/02 13:30')
        self.assertEqual(mm.quote_time(None,now=now),'—')

class RowGUI(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        p=patch.object(mm,'CONFIG',Path(self.d.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',lambda self:None); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.geometry('440x380'); self.root.update(); self.addCleanup(self.app.close)
    def test_hover_and_click_delete_only_current_page(self):
        a=self.app; item=a.cfg['items'][0][:]; orig=a.cfg['active_page']; pid=a.create_page('另一頁'); a.add_item(item,page_id=pid); a.switch_page(orig); self.root.update()
        rows=a.row_widgets; self.assertTrue(all(r['delete'].cget('text')=='' for r in rows))
        rows[0]['widgets'][1].event_generate('<Motion>',x=5,y=5,warp=True); self.root.update(); a.update_row_hover()
        self.assertEqual(rows[0]['delete'].cget('text'),'×'); self.assertTrue(all(r['delete'].cget('text')=='' for r in rows[1:]))
        rows[0]['delete'].event_generate('<Button-1>',x=5,y=5); self.root.update(); self.assertNotIn(item,a.cfg['items']); self.assertIn(item,next(p for p in a.cfg['pages'] if p['id']==pid)['items']); self.assertNotIn(item,mm.load_config()['items'])
    def test_drag_event_and_refresh_preserve_order(self):
        a=self.app; before=[x[:] for x in a.cfg['items']]; row=a.row_widgets[0]['widgets'][0]; target=a.row_widgets[2]['widgets'][0]
        row.event_generate('<ButtonPress-1>',x=5,y=5); self.root.update(); self.assertIsNotNone(a.row_drag)
        a.draw(); self.assertTrue(row.winfo_exists())
        y=target.winfo_rooty()+target.winfo_height()//2; x=row.winfo_rootx()+5
        row.event_generate('<B1-Motion>',rootx=x,rooty=y,x=5,y=y-row.winfo_rooty()); self.root.update(); self.assertEqual(a.row_drag['target'],2)
        row.event_generate('<ButtonRelease-1>',rootx=x,rooty=y,x=5,y=y-row.winfo_rooty()); self.root.update()
        expected=before[1:3]+before[:1]+before[3:]; self.assertEqual(a.cfg['items'],expected); self.assertEqual(mm.load_config()['items'],expected)
        a.set_mode('ticker'); self.root.update(); names=[a.ticker_canvas.itemcget(i,'text') for i in a.ticker_canvas.find_withtag('quote_0')]; self.assertTrue(any(expected[0][2] in x for x in names))
    def test_time_in_all_modes_and_missing(self):
        a=self.app; key=tuple(a.cfg['items'][0][:2]); ts=datetime.now(mm.TZ).replace(hour=13,minute=31,second=0).timestamp(); a.quotes[key]=mm.result(100,1,1,ts,'mock'); a.draw(); self.root.update()
        self.assertTrue(any(w.cget('text')=='13:31' for w in a.row_widgets[0]['widgets'] if isinstance(w,tk.Label))); self.assertTrue(any(w.cget('text')=='—' for w in a.row_widgets[1]['widgets'] if isinstance(w,tk.Label)))
        a.set_mode('full'); self.assertTrue(any('13:31:00' in w.cget('text') for w in a.row_widgets[0]['widgets'] if isinstance(w,tk.Label)))
        a.set_mode('tiny'); self.assertTrue(any(isinstance(w,tk.Label) and w.cget('text')=='13:31' for w in a.body.winfo_children()))
        a.set_mode('ticker'); self.root.update(); self.assertTrue(any('13:31' in a.ticker_canvas.itemcget(i,'text') for i in a.ticker_canvas.find_withtag('quote_0')))
    def test_delete_last_and_cancel_drag_switch(self):
        a=self.app; orig=a.cfg['active_page']; pid=a.create_page('空清單'); item=['TW','6202','盛群']; a.add_item(item); self.root.update(); a.row_drag_start(SimpleNamespace(),0); a.switch_page(orig); self.assertIsNone(a.row_drag); a.switch_page(pid); self.assertTrue(a.remove_item(item)); self.assertFalse(a.cfg['items']); self.assertEqual(mm.load_config()['items'],[])
if __name__=='__main__': unittest.main()
