"""V2.0 interaction tests; no live requests or real registry changes."""
import tempfile, time, tkinter as tk, unittest
from tkinter import ttk
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch, Mock
import mini_market as mm


def children(w):
    for x in w.winfo_children():
        yield x
        yield from children(x)


class V20PolicyTest(unittest.TestCase):
    def test_presets_per_mode(self):
        for mode in mm.MODE_LABELS:
            self.assertEqual(mm.preset_columns(mode,'compact'),['price','pct'])
            self.assertEqual(mm.preset_columns(mode,'complete'),mm.allowed_columns(mode))
            self.assertEqual(mm.preset_columns(mode,'default'),mm.DEFAULT_COLUMNS[mode])
            self.assertEqual('spark' in mm.preset_columns(mode,'trend'),mode in ('mini','full'))
        with self.assertRaises(ValueError): mm.preset_columns('unknown','default')

    def test_key_probe_no_fallback(self):
        with patch.object(mm,'data_request',return_value={'symbol':'2330','lastPrice':100}) as req, patch.object(mm,'yahoo') as yahoo:
            self.assertTrue(mm.probe_fugle_key(' test-secret ')[0]); req.assert_called_once_with('https://api.fugle.tw/marketdata/v1.0/stock/intraday/quote/2330',{'X-API-KEY':'test-secret'}); yahoo.assert_not_called()
        with patch.object(mm,'data_request') as req:
            self.assertFalse(mm.probe_fugle_key(' ')[0]); req.assert_not_called()
        with patch.object(mm,'data_request',return_value={'symbol':'2330'}): self.assertFalse(mm.probe_fugle_key('x')[0])
        for code in (401,403,429):
            with patch.object(mm,'data_request',side_effect=HTTPError('https://example.test',code,'test-secret',{},None)):
                ok,msg=mm.probe_fugle_key('test-secret'); self.assertFalse(ok); self.assertIn(str(code),msg); self.assertNotIn('test-secret',msg)


class V20GuiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p=patch.object(mm,'CONFIG',Path(self.tmp.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',autospec=True); self.refresh=p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.update(); self.addCleanup(self.cleanup)
    def cleanup(self):
        if self.root.winfo_exists(): self.app.close()
    def button(self,w,label): return next(x for x in children(w) if isinstance(x,tk.Button) and x.cget('text')==label)
    def hub(self):
        w=self.app.settings(); self.root.update(); return w,next(x for x in children(w) if isinstance(x,ttk.Notebook))
    def test_direct_mode_menu_and_narrow_controls(self):
        a=self.app; a.root.geometry('320x240'); self.root.update()
        self.assertTrue(a.mode_button.winfo_ismapped()); self.assertTrue(self.button(self.root,'＋股票').winfo_ismapped()); self.assertTrue(self.button(self.root,'設定').winfo_ismapped())
        menu=tk.Menu(self.root,tearoff=False); a.populate_mode_menu(menu); menu.invoke(1); self.root.update(); self.assertEqual(a.cfg['mode'],'full')
        menu=tk.Menu(self.root,tearoff=False); a.populate_mode_menu(menu); menu.invoke(3); self.root.update(); self.assertEqual(a.cfg['mode'],'ticker'); self.assertTrue(a.alpha_scale.winfo_ismapped()); self.assertEqual(mm.load_config()['mode'],'ticker')
        if menu.winfo_exists(): menu.destroy()
    def test_preset_isolated_and_no_refresh(self):
        a=self.app; self.refresh.reset_mock(); original=a.cfg['columns']['full'][:]; alpha=a.cfg['alpha']; a.apply_preset('compact')
        self.assertEqual(a.cfg['columns']['mini'],['price','pct']); self.assertEqual(a.cfg['columns']['full'],original); self.assertEqual(a.cfg['alpha'],alpha); self.refresh.assert_not_called(); self.assertEqual(mm.load_config()['columns']['mini'],['price','pct'])
    def test_settings_center_interval_custom_and_mode(self):
        a=self.app; w,nb=self.hub(); self.assertEqual([nb.tab(x,'text') for x in nb.tabs()],['行情','顯示','工具']); self.assertIs(a.settings(),w)
        market=nb.nametowidget(nb.tabs()[0]); cb=next(x for x in children(market) if isinstance(x,ttk.Combobox)); cb.set('47'); self.button(market,'套用').invoke(); self.assertEqual(a.cfg['interval'],47); self.assertEqual(mm.load_config()['interval'],47)
        nb.select(1); self.root.update(); display=nb.nametowidget(nb.tabs()[1]); cb=next(x for x in children(display) if isinstance(x,ttk.Combobox)); cb.set('詳細'); cb.event_generate('<<ComboboxSelected>>'); self.root.update(); self.assertEqual(a.cfg['mode'],'full'); self.button(display,'走勢').invoke(); self.assertEqual(a.cfg['columns']['full'],['price','pct','spark','time']); w.destroy()
    def test_tools_open_existing_dialog_without_hub(self):
        a=self.app; w,nb=self.hub(); nb.select(2); self.root.update(); self.button(w,'備份 / 版本更新 ›').invoke(); self.assertFalse(w.winfo_exists()); self.assertTrue(a.maintenance_window.winfo_exists()); a.maintenance_window.destroy()
        w,nb=self.hub(); self.button(w,'進階股票清單編輯 ›').invoke(); self.assertFalse(w.winfo_exists()); self.assertTrue(a.advanced_window.winfo_exists()); a.advanced_window.destroy()
    def test_key_check_apply_and_not_persist(self):
        a=self.app; w,nb=self.hub(); market=nb.nametowidget(nb.tabs()[0]); entry=next(x for x in market.winfo_children() if isinstance(x,ttk.Entry)); entry.delete(0,'end'); entry.insert(0,'test-secret')
        with patch.object(mm,'probe_fugle_key',return_value=(True,'測試成功')) as probe:
            self.button(market,'測試連線').invoke(); end=time.monotonic()+2
            while time.monotonic()<end and str(self.button(market,'測試連線').cget('state'))=='disabled': self.root.update(); time.sleep(.01)
            probe.assert_called_once_with('test-secret'); self.assertTrue(any(isinstance(x,tk.Label) and x.cget('text')=='測試成功' for x in children(market))); self.assertNotEqual(a.key,'test-secret')
        self.button(market,'套用金鑰').invoke(); self.assertEqual(a.key,'test-secret'); a.save(); self.assertNotIn('test-secret',mm.CONFIG.read_text()); w.destroy()
    def test_cancel_probe_on_hub_close(self):
        w,nb=self.hub(); market=nb.nametowidget(nb.tabs()[0]); entry=next(x for x in market.winfo_children() if isinstance(x,ttk.Entry)); entry.insert(0,'test-secret')
        with patch.object(mm,'probe_fugle_key',side_effect=lambda k:(time.sleep(.1), 'done')):
            self.button(market,'測試連線').invoke(); w.destroy(); end=time.monotonic()+.25
            while time.monotonic()<end: self.root.update(); time.sleep(.01)
        self.assertFalse(w.winfo_exists())

    def test_repository_prefill_is_not_auto_saved(self):
        a=self.app; a.cfg['update_repo']=''; a.cfg['update_on_start']=False
        w=a.maintenance_settings(); self.root.update(); entry=next(x for x in children(w) if isinstance(x,ttk.Entry)); self.assertEqual(entry.get(),'tschiyu/MiniMarket'); self.assertEqual(a.cfg['update_repo'],''); self.assertFalse(a.cfg['update_on_start']); w.destroy()
        a.cfg['update_repo']='other/fork'; w=a.maintenance_settings(); self.root.update(); entry=next(x for x in children(w) if isinstance(x,ttk.Entry)); self.assertEqual(entry.get(),'other/fork'); w.destroy()
