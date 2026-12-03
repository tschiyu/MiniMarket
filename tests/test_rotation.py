"""Page rotation: deterministic policy, real Tk scheduling, and interaction guards."""
import json
import tempfile
import time
import tkinter as tk
from pathlib import Path
import unittest
from unittest.mock import patch
import mini_market as mm


class RotationPolicyTest(unittest.TestCase):
    def setUp(self):
        self.cfg = mm.default_config()
        self.cfg['pages'] += [dict(id='b', name='B', items=[['US','NVDA','NVIDIA']]),
                              dict(id='c', name='C', items=[]),
                              dict(id='d', name='D', items=[['US','AAPL','Apple']])]

    def test_selection_order_wrap_and_empty(self):
        c = self.cfg
        self.assertEqual(mm.rotation_pages(c), ['page1','b','d'])
        self.assertEqual(mm.next_rotation_page(c), 'b')
        c['active_page']='d'; self.assertEqual(mm.next_rotation_page(c), 'page1')
        c['rotation'].update(all_pages=False,page_ids=['d','b','c'],skip_empty=False)
        self.assertEqual(mm.rotation_pages(c), ['b','c','d'])
        c['active_page']='page1'; self.assertEqual(mm.next_rotation_page(c), 'b')
        c['active_page']='b'; self.assertEqual(mm.next_rotation_page(c), 'c')
        c['rotation']['skip_empty']=True; self.assertEqual(mm.next_rotation_page(c),'d')
        c['rotation']['page_ids']=['c','b']; self.assertIsNone(mm.next_rotation_page(c))
        c['rotation']['page_ids']=[]; self.assertIsNone(mm.next_rotation_page(c))

    def test_normalization_and_migration(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'):
            mm.CONFIG.write_text(json.dumps({'items':[['TW','2330','A']]}))
            c=mm.load_config(); self.assertEqual(c['rotation'],mm.DEFAULT_ROTATION)
            mm.CONFIG.write_text(json.dumps(dict(self.cfg,rotation={'enabled':True,'interval':900,'all_pages':False,'page_ids':['d','d','deleted','b'],'pause_hover':'false','skip_empty':False})))
            c=mm.load_config(); self.assertEqual(c['rotation'],dict(enabled=True,interval=60,all_pages=False,page_ids=['b','d'],pause_hover=True,skip_empty=False))
            mm.save_config(c); self.assertEqual(mm.load_config(),c)
            r=mm.normalize_rotation({'interval':'NaN','page_ids':'b','enabled':1},c['pages'])
            self.assertEqual(r,mm.DEFAULT_ROTATION)
            self.assertEqual(mm.normalize_rotation({'interval':1},c['pages'])['interval'],5)


class RotationGUI(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        p=patch.object(mm,'CONFIG',Path(d.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',autospec=True); self.refresh=p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.a=mm.App(self.root); self.addCleanup(self.a.close); self.root.update()
        self.first=self.a.cfg['active_page']; self.second=self.a.create_page('US'); self.a.add_item(['US','NVDA','NVIDIA'])
        self.empty=self.a.create_page('Empty'); self.a.switch_page(self.first)
        self.a.cfg['rotation'].update(enabled=True,interval=5,pause_hover=False); self.a.reset_rotation()
        self.root.update()

    def tick(self):
        self.a.stop_rotation(); self.a.rotation_tick()
    def due(self):
        self.a.rotation_due=time.monotonic()-1; self.tick()
    def spin(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end: self.root.update(); time.sleep(.01)

    def test_actual_timer_all_modes_and_single_job(self):
        a=self.a
        for mode in ('mini','full','tiny','ticker'):
            a.set_mode(mode); a.switch_page(self.first); self.root.update(); a.rotation_due=time.monotonic()-1
            self.spin(.40); self.assertEqual(a.cfg['active_page'],self.second,mode)
            self.assertIsNotNone(a.rotation_job); self.assertGreater(a.rotation_due,time.monotonic())
            self.due(); self.assertEqual(a.cfg['active_page'],self.first,mode)
            if mode=='ticker': self.assertIsNotNone(a.ticker_job); self.assertGreater(a.ticker_period,0)
        a.toggle_rotation(); self.assertIsNone(a.rotation_job); self.assertFalse(mm.load_config()['rotation']['enabled'])
        a.toggle_rotation(); self.assertIsNotNone(a.rotation_job); self.assertTrue(mm.load_config()['rotation']['enabled'])

    def test_busy_wait_and_preserve_alerts(self):
        a=self.a; rule=a.add_alert(['US','AAPL','Apple'],'above',100,now=1000)
        a.busy=True; generation=a.generation; self.due()
        self.assertEqual(a.cfg['active_page'],self.first); self.assertEqual(a.generation,generation)
        self.assertLess(a.rotation_due,time.monotonic())
        a.busy=False; self.tick(); self.assertEqual(a.cfg['active_page'],self.second)
        self.assertIn(rule['item'],a.poll_items()); self.assertGreater(a.generation,generation)

    def test_dialog_menu_drag_and_hover_pause(self):
        a=self.a
        w=a.settings(); self.root.update(); self.due(); self.assertEqual(a.cfg['active_page'],self.first); self.assertGreater(a.rotation_due,time.monotonic()); w.destroy()
        m=tk.Menu(self.root,tearoff=False); m.add_command(label='Test'); m.post(15,15); self.root.update(); self.assertTrue(a.rotation_blocked()); self.due(); self.assertEqual(a.cfg['active_page'],self.first); m.unpost(); m.destroy()
        a.row_drag={'test':True}; self.due(); self.assertEqual(a.cfg['active_page'],self.first); a.row_drag=None
        a.set_mode('ticker'); a.ticker_dragging=True; self.due(); self.assertEqual(a.cfg['active_page'],self.first); a.ticker_dragging=False
        a.cfg['rotation']['pause_hover']=True
        with patch.object(self.root,'winfo_containing',return_value=self.root): self.due(); self.assertEqual(a.cfg['active_page'],self.first); self.assertGreater(a.rotation_due,time.monotonic())
        with patch.object(self.root,'winfo_containing',return_value=None): self.due(); self.assertEqual(a.cfg['active_page'],self.second)

    def test_manual_switch_resets_and_delete_prunes_ids(self):
        a=self.a; a.rotation_due=time.monotonic()-1; a.switch_page(self.first); self.assertGreater(a.rotation_due,time.monotonic())
        a.cfg['rotation'].update(all_pages=False,page_ids=[self.first,self.second,self.empty],skip_empty=False)
        a.rename_page(self.second,'US renamed'); self.assertIn(self.second,a.cfg['rotation']['page_ids'])
        a.switch_page(self.second); a.move_page(-1); self.due(); self.assertEqual(a.cfg['active_page'],self.first)
        a.delete_page(self.second); self.assertNotIn(self.second,a.cfg['rotation']['page_ids']); self.assertEqual(mm.load_config()['rotation']['page_ids'],[self.first,self.empty]); self.due(); self.assertEqual(a.cfg['active_page'],self.empty)
        a.cfg['rotation']['skip_empty']=True; self.due(); self.assertEqual(a.cfg['active_page'],self.empty)

    def test_dialog_apply_and_persistent_selection(self):
        a=self.a; w=a.rotation_settings(); self.root.update()
        from tkinter import ttk
        checks=[x for x in w.winfo_children() if isinstance(x,ttk.Checkbutton)]
        next(x for x in checks if x.cget('text').startswith('所有分頁')).invoke()
        frame=next(x for x in w.winfo_children() if isinstance(x,ttk.LabelFrame))
        next(x for x in frame.winfo_children() if x.cget('text').startswith('Empty')).invoke()
        spin=next(x for f in w.winfo_children() for x in f.winfo_children() if isinstance(x,ttk.Spinbox)); spin.set('25')
        button=next(x for f in w.winfo_children() for x in f.winfo_children() if isinstance(x,tk.Button) and x.cget('text')=='套用並儲存'); button.invoke()
        self.assertFalse(w.winfo_exists()); r=mm.load_config()['rotation']; self.assertTrue(r['enabled']); self.assertFalse(r['all_pages']); self.assertEqual(r['interval'],25); self.assertEqual(r['page_ids'],[self.first,self.second]); self.assertTrue(a.page_caption().startswith('↻'))

    def test_saved_enabled_starts_after_restart(self):
        a=self.a; a.save(); a.stop_rotation()
        r=tk.Toplevel(self.root)
        # App requires a real Tk root; verify restart in a separate root.
        r.destroy(); other=tk.Tk(); b=mm.App(other)
        try:
            self.assertTrue(b.cfg['rotation']['enabled']); self.assertIsNotNone(b.rotation_job); self.assertGreater(b.rotation_due,time.monotonic()); b.stop_rotation(); self.assertIsNone(b.rotation_job)
        finally: b.close()
