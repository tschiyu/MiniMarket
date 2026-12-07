"""Live opacity controls: native window requests, persistence and all four modes."""
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
import mini_market as mm


class OpacityGUI(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        p=patch.object(mm,'CONFIG',Path(temp.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',autospec=True); self.refresh=p.start(); self.addCleanup(p.stop)
        cfg=mm.default_config(); cfg['alpha']=.85; mm.save_config(cfg)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.update(); self.addCleanup(self.app.close)

    def spin(self,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            self.root.update(); time.sleep(.01)

    def test_all_modes_live_and_persist(self):
        a=self.app
        for mode,value in [('mini',.75),('full',.60),('tiny',.95),('ticker',.50)]:
            a.set_mode(mode); self.root.update(); self.assertTrue(a.alpha_scale.winfo_ismapped(),mode)
            self.assertEqual(round(a.alpha_scale.get(),2),a.cfg['alpha'])
            generation=a.generation; self.refresh.reset_mock(); widget=a.alpha_scale
            with patch.object(self.root,'attributes',wraps=self.root.attributes) as attr:
                widget.set(value); self.assertEqual(a.cfg['alpha'],value); attr.assert_called_with('-alpha',value)
            self.assertEqual(a.alpha_label.cget('text'),f'{round(value*100)}%')
            a.draw(); self.assertIs(a.alpha_scale,widget); self.assertEqual(a.generation,generation); self.refresh.assert_not_called()
            a.opacity_release(); self.assertEqual(mm.load_config()['alpha'],value)

    def test_mouse_drag_release_and_rotation_guard(self):
        a=self.app; a.cfg['rotation']['pause_hover']=False; s=a.alpha_scale
        self.root.update(); x,y=s.coords(.85); end,_=s.coords(.60)
        s.event_generate('<ButtonPress-1>',x=int(x),y=int(y)); self.root.update(); self.assertTrue(a.rotation_blocked())
        s.event_generate('<B1-Motion>',x=int(end),y=int(y)); self.root.update(); self.assertLess(a.cfg['alpha'],.8)
        s.event_generate('<ButtonRelease-1>',x=int(end),y=int(y)); self.root.update()
        self.assertFalse(a.alpha_dragging); self.assertIsNone(a.alpha_save_job); self.assertEqual(mm.load_config()['alpha'],a.cfg['alpha'])

    def test_debounced_save(self):
        a=self.app
        with patch.object(mm,'save_config',wraps=mm.save_config) as save:
            for alpha in (.80,.78,.74,.70): a.alpha_scale.set(alpha)
            self.assertEqual(a.cfg['alpha'],.70); self.assertEqual(mm.load_config()['alpha'],.85); save.assert_not_called()
            self.spin(.45); save.assert_called_once(); self.assertEqual(mm.load_config()['alpha'],.70)
            self.assertIsNone(a.alpha_save_job)

    def test_settings_does_not_overwrite_live_value(self):
        a=self.app; w=a.advanced_settings(); self.root.update(); a.alpha_scale.set(.62)
        b=next(x for x in w.winfo_children() if isinstance(x,tk.Button) and x.cget('text')=='儲存並更新'); b.invoke(); self.root.update()
        self.assertEqual(a.cfg['alpha'],.62); self.assertEqual(mm.load_config()['alpha'],.62); self.assertAlmostEqual(a.alpha_scale.get(),.62)

    def test_pending_save_survives_rebuild_and_close(self):
        a=self.app; a.alpha_scale.set(.71); a.render(False); self.root.update()
        self.assertAlmostEqual(a.alpha_scale.get(),.71); self.assertIsNotNone(a.alpha_save_job)
        a.close(); self.assertEqual(mm.load_config()['alpha'],.71); self.assertIsNone(a.alpha_save_job)
        root=tk.Tk(); app=mm.App(root)
        try:
            root.update(); self.assertAlmostEqual(app.alpha_scale.get(),.71); self.assertEqual(app.alpha_label.cget('text'),'71%')
        finally: app.close()

    def test_narrow_ticker_preserves_quote_area(self):
        a=self.app; a.cfg['ticker_width']=320; a.set_mode('ticker'); self.root.update()
        self.assertTrue(a.alpha_scale.winfo_ismapped()); self.assertGreater(a.ticker_canvas.winfo_width(),100)
        self.assertFalse(a.status.winfo_ismapped()); a.alpha_scale.set(.65); a.opacity_release()
        self.assertEqual(mm.load_config()['alpha'],.65)

    def test_limits_and_invalid_values(self):
        a=self.app
        for bad in ('nan','inf','bad',None): a.set_opacity(bad)
        self.assertEqual(a.cfg['alpha'],.85)
        a.alpha_scale.set(.1); self.assertEqual(a.cfg['alpha'],.5)
        a.alpha_scale.set(1.3); self.assertEqual(a.cfg['alpha'],1.)
        a.opacity_release(); self.assertEqual(mm.load_config()['alpha'],1.)

if __name__=='__main__': unittest.main()
