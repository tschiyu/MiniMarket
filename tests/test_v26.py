"""Live ticker resizing and speed; test actual Tk widget event bindings."""
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
import mini_market as mm

class TickerLiveGUI(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        p=patch.object(mm,'CONFIG',Path(temp.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',autospec=True); self.refresh=p.start(); self.addCleanup(p.stop)
        cfg=mm.default_config(); cfg['ticker_width']=760; cfg['ticker_geometry']='760x30+30+40'; mm.save_config(cfg)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.update(); self.app.set_mode('ticker'); self.root.update(); self.refresh.reset_mock(); self.addCleanup(self.cleanup)
    def cleanup(self):
        if not self.app.closing: self.app.close()
    def spin(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end: self.root.update(); time.sleep(.01)
    def mouse(self,w,seq,x):
        w.event_generate(seq,x=3,y=5,rootx=x,rooty=w.winfo_rooty()+5); self.root.update()
    def test_resize_drag_both_directions_and_save(self):
        a=self.app; r=self.root; grip=a.ticker_resize_grip; canvas=a.ticker_canvas; height=r.winfo_height(); pos=(r.winfo_x(),r.winfo_y()); old_gen=a.generation
        x=grip.winfo_rootx()+3; self.mouse(grip,'<ButtonPress-1>',x); self.assertTrue(a.rotation_blocked())
        self.mouse(grip,'<B1-Motion>',x+150); self.assertEqual(r.winfo_width(),910); self.assertEqual(a.cfg['ticker_width'],910)
        self.mouse(grip,'<B1-Motion>',x-200); self.assertEqual(r.winfo_width(),560); self.assertEqual(mm.load_config()['ticker_width'],760)
        self.mouse(grip,'<ButtonRelease-1>',x-200); self.assertEqual(mm.load_config()['ticker_width'],560); self.assertIsNone(a.ticker_resize_origin)
        self.assertIs(a.ticker_canvas,canvas); self.assertEqual(r.winfo_height(),height); self.assertEqual((r.winfo_x(),r.winfo_y()),pos); self.assertEqual(a.generation,old_gen); self.refresh.assert_not_called()
    def test_width_limits_and_responsive_controls(self):
        a=self.app; a.set_ticker_width(1); self.root.update(); self.assertEqual(self.root.winfo_width(),320)
        self.assertFalse(a.ticker_speed_scale.winfo_ismapped()); self.assertTrue(a.ticker_speed_label.winfo_ismapped()); self.assertTrue(a.ticker_resize_grip.winfo_ismapped()); self.assertTrue(a.alpha_scale.winfo_ismapped()); self.assertGreater(a.ticker_canvas.winfo_width(),100)
        self.assertFalse(a.status.winfo_ismapped()); a.set_ticker_width(9999); self.root.update(); self.assertEqual(self.root.winfo_width(),min(2400,self.root.winfo_screenwidth())); self.assertTrue(a.status.winfo_ismapped()); self.assertTrue(a.ticker_speed_scale.winfo_ismapped()); a.flush_ticker_controls()
        for bad in ('nan','inf','abc',None): a.set_ticker_width(bad)
        self.assertEqual(a.cfg['ticker_width'],min(2400,self.root.winfo_screenwidth()))
    def test_speed_slider_live_and_no_rebuild_or_refresh(self):
        a=self.app; a.toggle_ticker_pause(); self.root.update(); scale=a.ticker_speed_scale; canvas=a.ticker_canvas; ids=canvas.find_all(); x,y=scale.coords(55); end,_=scale.coords(140)
        scale.event_generate('<ButtonPress-1>',x=int(x),y=int(y)); self.root.update(); self.assertTrue(a.rotation_blocked())
        scale.event_generate('<B1-Motion>',x=int(end),y=int(y)); self.root.update(); self.assertGreater(a.cfg['ticker_speed'],110)
        self.assertEqual(mm.load_config()['ticker_speed'],55); scale.event_generate('<ButtonRelease-1>',x=int(end),y=int(y)); self.root.update()
        self.assertFalse(a.ticker_speed_dragging); self.assertEqual(mm.load_config()['ticker_speed'],a.cfg['ticker_speed']); self.assertIs(a.ticker_canvas,canvas); self.assertEqual(canvas.find_all(),ids); self.assertTrue(a.ticker_paused); self.refresh.assert_not_called()
    def test_compact_speed_drag_and_keyboard(self):
        a=self.app; a.set_ticker_width(320); self.root.update(); a.flush_ticker_controls(); label=a.ticker_speed_label; x=label.winfo_rootx()+3
        self.mouse(label,'<ButtonPress-1>',x); self.assertTrue(a.rotation_blocked()); self.mouse(label,'<B1-Motion>',x+40); self.assertEqual(a.cfg['ticker_speed'],95)
        self.mouse(label,'<ButtonRelease-1>',x+40); self.assertEqual(mm.load_config()['ticker_speed'],95); self.assertFalse(a.ticker_speed_dragging)
        label.event_generate('<MouseWheel>',delta=120); self.root.update(); self.assertEqual(a.cfg['ticker_speed'],100); a.flush_ticker_controls()
    def test_debounce_and_limits(self):
        a=self.app
        with patch.object(mm,'save_config',wraps=mm.save_config) as save:
            for v in (600,610,620): a.set_ticker_width(v)
            for v in (60,65,70): a.set_ticker_speed(v)
            save.assert_not_called(); self.spin(.45); save.assert_called_once(); self.assertEqual(mm.load_config()['ticker_width'],620); self.assertEqual(mm.load_config()['ticker_speed'],70)
        a.set_ticker_speed(-100); self.assertEqual(a.cfg['ticker_speed'],15); a.set_ticker_speed(1000); self.assertEqual(a.cfg['ticker_speed'],180)
        for bad in (None,'bad','nan','inf'): a.set_ticker_speed(bad)
        self.assertEqual(a.cfg['ticker_speed'],180)
    def test_mode_switch_and_restart_preserve_separate_geometry(self):
        a=self.app; old=a.cfg['window_geometries']['mini']; a.set_ticker_width(640); a.set_ticker_speed(123); self.root.update(); a.set_mode('mini'); self.root.update(); self.assertEqual(a.cfg['window_geometries']['mini'],old); a.set_mode('ticker'); self.root.update(); self.assertEqual(self.root.winfo_width(),640); self.assertEqual(a.cfg['ticker_speed'],123)
        a.close(); root=tk.Tk(); app=mm.App(root)
        try:
            root.update(); self.assertEqual(root.winfo_width(),640); self.assertEqual(app.ticker_speed_scale.get(),123); self.assertEqual(app.ticker_speed_label.cget('text'),'速123')
        finally: app.close()
    def test_settings_values_sync_and_apply_without_rebuild(self):
        a=self.app; w=a.settings(); self.root.update(); canvas=a.ticker_canvas; a.set_ticker_width(650); a.set_ticker_speed(90); self.root.update(); self.assertEqual(w.ticker_width_var.get(),'650'); self.assertEqual(w.ticker_speed_var.get(),'90')
        w.ticker_width_var.set('700'); w.ticker_speed_var.set('80')
        def walk(widget):
            for child in widget.winfo_children():
                yield child; yield from walk(child)
        b=next(child for child in walk(w) if isinstance(child,tk.Button) and child.cget('text')=='套用' and child.master.winfo_children()[0].cget('text')=='跑馬燈寬度 / 速度')
        b.invoke(); self.root.update(); self.assertEqual(self.root.winfo_width(),700); self.assertEqual(a.cfg['ticker_speed'],80); self.assertIs(a.ticker_canvas,canvas); self.assertEqual(mm.load_config()['ticker_speed'],80); w.destroy(); self.refresh.assert_not_called()
    def test_speed_used_by_next_animation_tick(self):
        a=self.app; a.stop_ticker(); a.ticker_offset=0.; a.ticker_tick_time=100.; a.ticker_period=500; a.set_ticker_speed(100)
        with patch.object(mm.time,'monotonic',return_value=100.1): a.ticker_tick()
        self.assertAlmostEqual(a.ticker_offset,10); a.stop_ticker(); a.set_ticker_speed(20); a.ticker_tick_time=101.
        with patch.object(mm.time,'monotonic',return_value=101.1): a.ticker_tick()
        self.assertAlmostEqual(a.ticker_offset,12)

if __name__=='__main__': unittest.main()
