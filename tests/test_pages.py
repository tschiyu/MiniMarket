import json, tempfile, time, unittest, tkinter as tk
from pathlib import Path
from unittest.mock import patch
import mini_market as mm

class ConfigTest(unittest.TestCase):
    def test_migrate_v03(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'):
            items=[['TW','6202','盛群'],['US','NVDA','NVIDIA']]
            mm.CONFIG.write_text(json.dumps({'items':items,'mode':'ticker','ticker_width':510,'alpha':.85}),encoding='utf8')
            cfg=mm.load_config(); self.assertEqual(cfg['items'],items); self.assertEqual(cfg['pages'][0]['items'],items); self.assertEqual(cfg['ticker_width'],510); self.assertEqual(cfg['mode'],'ticker'); self.assertEqual(cfg['alpha'],.85)
            mm.save_config(cfg); self.assertEqual(mm.load_config(),cfg)
    def test_empty_page_persists(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'):
            cfg=mm.default_config(); cfg['pages'].append({'id':'new','name':'空清單','items':[]}); cfg['active_page']='new'; cfg['items']=[]; mm.save_config(cfg)
            saved=mm.load_config(); self.assertEqual(saved['items'],[]); self.assertEqual(saved['active_page'],'new'); self.assertEqual(len(saved['pages']),2)

class PageGUI(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        p=patch.object(mm,'CONFIG',Path(self.d.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',lambda self:None); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.update(); self.addCleanup(self.cleanup_root)
    def cleanup_root(self):
        if self.root.winfo_exists(): self.app.close()
    def test_create_rename_reorder_delete(self):
        a=self.app; orig=a.cfg['active_page']; pid=a.create_page('美股'); self.assertEqual(a.cfg['items'],[])
        with self.assertRaises(ValueError): a.create_page('美股')
        a.rename_page(pid,'US'); a.move_page(-1); self.assertEqual(a.cfg['pages'][0]['id'],pid)
        a.delete_page(pid); self.assertEqual(a.cfg['active_page'],orig); self.assertGreater(len(a.cfg['items']),0)
        with self.assertRaises(ValueError): a.delete_page(orig)
    def test_cross_page_search_and_duplicate(self):
        a=self.app; orig=a.cfg['active_page']; pid=a.create_page('觀察'); a.switch_page(orig)
        item=['TW','6202.TW','盛群']; q=mm.result(43.55,1.35,3.2,1700000000,'mock')
        with patch.object(mm,'search_symbols',return_value=([item],[])), patch.object(mm,'fetch',return_value=q):
            w=a.search(); w.query.set('6202'); w.do_search(); end=time.monotonic()+2
            while w.preview is None and time.monotonic()<end: self.root.update(); time.sleep(.01)
            self.assertIsNotNone(w.preview); w.target_box.current(1); w.target_changed(); w.add_selected(); self.assertNotIn(item,a.cfg['items']); self.assertIn(item,a.cfg['pages'][1]['items']); self.assertIn('觀察',w.status.cget('text'))
            w.add_selected(); self.assertIn('已在',w.status.cget('text')); w.target_box.current(0); w.target_changed(); w.add_selected(); self.assertIn(item,a.cfg['items']); w.close()
        a.switch_page(pid); self.assertEqual(a.cfg['items'],[item]); self.assertEqual(mm.load_config()['active_page'],pid)
    def test_empty_and_switch_all_modes(self):
        a=self.app; orig=a.cfg['active_page']; pid=a.create_page('空白')
        for mode in ('tiny','full','mini','ticker'):
            a.set_mode(mode); self.root.update(); a.next_item(); a.draw(); self.root.update()
            if mode=='ticker': self.assertEqual(a.ticker_period,0)
            a.switch_page(orig); self.root.update(); self.assertTrue(a.cfg['items'])
            if mode=='ticker': self.assertGreater(a.ticker_period,0)
            a.switch_page(pid); self.root.update(); self.assertEqual(a.cfg['items'],[])
    def test_deleted_target_rejected(self):
        a=self.app; pid=a.create_page('臨時'); a.delete_page(pid)
        with self.assertRaisesRegex(ValueError,'不存在'): a.add_item(['US','MSFT','Microsoft'],page_id=pid)
    def test_switch_discards_old_inflight_quotes(self):
        a=self.app; old_gen=a.generation; a.create_page('新分頁'); a.messages.put((old_gen,[(('US','NVDA'),mm.result(100,1,1,1700000000,'mock'),None)])); a.drain(); self.assertNotIn(('US','NVDA'),a.quotes)
    def test_settings_edits_captured_page(self):
        a=self.app; orig=a.cfg['active_page']; pid=a.create_page('編輯'); w=a.advanced_settings(); a.switch_page(orig)
        t=next(x for x in w.winfo_children() if isinstance(x,tk.Text)); t.insert('1.0','US|MSFT|Microsoft'); b=next(x for x in w.winfo_children() if isinstance(x,tk.Button) and x.cget('text')=='儲存並更新'); b.invoke(); self.assertEqual(a.cfg['active_page'],orig); self.assertEqual(next(p for p in a.cfg['pages'] if p['id']==pid)['items'],[['US','MSFT','Microsoft']]); self.assertNotIn(['US','MSFT','Microsoft'],a.cfg['items'])
if __name__=='__main__': unittest.main()
