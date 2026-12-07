"""Personalization regressions; native credential test uses isolated dummy target."""
import os, sys, tempfile, unittest, uuid
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
import mini_market as mm
import credential_store as cs
from tests.test_v20 import children

class V22PolicyTest(unittest.TestCase):
    def test_credential_precedence_and_fallback(self):
        with patch.dict(os.environ,{'FUGLE_API_KEY':'env-test'}), patch.object(cs,'available',return_value=True), patch.object(cs,'read',return_value='vault-test'):
            self.assertEqual(cs.initial_key(),('vault-test','vault'))
        with patch.dict(os.environ,{'FUGLE_API_KEY':'env-test'}), patch.object(cs,'available',return_value=True), patch.object(cs,'read',return_value=''):
            self.assertEqual(cs.initial_key(),('env-test','environment'))
        with patch.dict(os.environ,{'FUGLE_API_KEY':'env-test'}), patch.object(cs,'available',return_value=True), patch.object(cs,'read',side_effect=OSError('failed')):
            self.assertEqual(cs.initial_key(),('env-test','error'))

    def test_invalid_credential_rejected_before_native_call(self):
        for key in ('','x'*2561,'a\x00b'):
            with patch.object(cs,'api') as api:
                with self.assertRaises(ValueError): cs.write(key)
                api.assert_not_called()

    def test_order_widths_and_profile_migration(self):
        cfg=mm.normalize_config({'items':[],'columns':{'mini':['pct','price','pct',{},'bad']},'column_widths':{'mini':{'price':90,'pct':999,'name':True}},'layouts':{'mini':{'工作':{'columns':['time','price','pct'],'widths':{'price':100}},'bad':{'columns':'x'}}},'key':'test-secret'})
        self.assertEqual(cfg['columns']['mini'],['pct','price']); self.assertEqual(cfg['column_widths']['mini'],{'price':90}); self.assertEqual(cfg['layouts']['mini']['工作']['columns'],['time','price','pct']); self.assertNotIn('bad',cfg['layouts']['mini']); self.assertNotIn('test-secret',str(cfg))
        self.assertEqual(mm.normalize_config({'items':[]})['columns'],mm.DEFAULT_COLUMNS)

@unittest.skipUnless(sys.platform=='win32','Windows Credential Manager only')
class V22NativeTest(unittest.TestCase):
    def test_native_credential_roundtrip(self):
        target='MiniMarket/Test/'+uuid.uuid4().hex
        try:
            cs.write('test-credential-not-real',target); self.assertEqual(cs.read(target),'test-credential-not-real')
            cs.write('new-test',target); self.assertEqual(cs.read(target),'new-test')
        finally: cs.delete(target)
        self.assertEqual(cs.read(target),'')

class V22GuiTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        for obj,key,val in ((mm,'CONFIG',Path(tmp.name)/'settings.json'),(mm.App,'refresh',lambda self:None),(cs,'initial_key',lambda:('','none'))):
            p=patch.object(obj,key,val); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.addCleanup(self.app.close); self.root.update()
    def button(self,w,text): return next(x for x in children(w) if isinstance(x,tk.Button) and x.cget('text')==text)
    def pages(self):
        a=self.app; src=a.cfg['active_page']; items=[i[:] for i in a.cfg['items']]; dst=a.create_page('觀察'); a.switch_page(src); return src,dst,items
    def test_copy_move_across_pages_and_duplicate_atomic(self):
        a=self.app; src,dst,items=self.pages(); a.transfer_items(src,dst,items[:2]); self.assertEqual(a.page_by_id(dst)['items'],items[:2]); self.assertEqual(a.cfg['items'],items)
        with self.assertRaises(ValueError): a.transfer_items(src,dst,[items[0],items[2]],True)
        self.assertEqual(a.cfg['items'],items); self.assertEqual(a.page_by_id(dst)['items'],items[:2]); a.transfer_items(src,dst,[items[3],items[2]],True); self.assertEqual(a.page_by_id(dst)['items'],items[:4]); self.assertEqual(a.cfg['items'],items[:2]+items[4:]); self.assertEqual(mm.load_config()['pages'],a.cfg['pages'])
    def test_capacity_and_identity(self):
        a=self.app; src,dst,items=self.pages(); a.page_by_id(dst)['items']=[['US',f'TEST{i}','Test'] for i in range(29)]
        with self.assertRaises(ValueError): a.transfer_items(src,dst,items[:2],True)
        self.assertEqual(a.cfg['items'],items); self.assertEqual(len(a.page_by_id(dst)['items']),29)
        a.page_by_id(dst)['items']=[['TW','2330.TW','台積電']]
        with self.assertRaises(ValueError): a.transfer_items(src,dst,[['TW','2330','台積電']],True)
    def test_batch_delete_undo_preserves_order_and_alert(self):
        a=self.app; src,dst,items=self.pages(); a.add_alert(items[1],'above',100); before=a.cfg['alerts'][:]
        a.delete_items(src,[items[1],items[4]]); self.assertEqual(a.cfg['items'],[i for i in items if i not in [items[1],items[4]]]); a.switch_page(dst); self.assertEqual(a.undo_delete(),(src,2)); self.assertEqual(a.page_by_id(src)['items'],items); self.assertEqual(a.cfg['alerts'],before); self.assertEqual(a.cfg['items'],[])
    def test_hover_delete_and_undo_collision(self):
        a=self.app; i=a.cfg['items'][0][:]; a.remove_item(i); a.add_item(i)
        with self.assertRaises(ValueError): a.undo_delete()
        self.assertEqual(a.cfg['items'].count(i),1)
    def test_manager_batch_ui_and_stale_selection(self):
        a=self.app; src,dst,items=self.pages(); w=a.watchlist_manager(); self.root.update(); tree=next(x for x in children(w) if isinstance(x,ttk.Treeview)); tree.selection_set('0','1'); self.button(w,'複製到目標').invoke(); self.assertEqual(a.page_by_id(dst)['items'],items[:2]); tree.selection_set('0'); a.move_item(0,2); self.button(w,'刪除').invoke(); self.assertEqual(len(a.cfg['items']),len(items)); w.destroy()
    def test_profile_order_roundtrip_and_isolation(self):
        a=self.app; full=a.cfg['columns']['full'][:]; a.cfg['columns']['mini']=['pct','price','time']; a.cfg['column_widths']['mini']={'price':100}; a.save_layout('工作'); a.apply_preset('compact'); a.cfg['column_widths']['mini']={}; a.apply_layout('工作'); self.assertEqual(a.cfg['columns']['mini'],['pct','price','time']); self.assertEqual(a.cfg['columns']['full'],full); self.assertEqual(mm.load_config()['column_widths']['mini'],{'price':100}); self.assertEqual(mm.load_config()['layouts']['mini']['工作']['columns'],['pct','price','time'])
    def test_layout_ui_move_order(self):
        a=self.app; w=a.layout_manager(); self.root.update(); ls=next(x for x in children(w) if isinstance(x,tk.Listbox)); ls.selection_set(1); self.button(w,'↑ 上移').invoke(); self.button(w,'套用順序').invoke(); self.assertEqual(a.cfg['columns']['mini'][:2],['pct','price']); w.destroy()
    def test_header_resize_persists(self):
        a=self.app; self.root.update(); label=next(x for x in children(a.body) if isinstance(x,tk.Label) and x.cget('text')=='價格'); label.event_generate('<ButtonPress-1>',x=3,y=3,rootx=100,rooty=100); label.event_generate('<B1-Motion>',x=50,y=3,rootx=147,rooty=100); label.event_generate('<ButtonRelease-1>',x=50,y=3,rootx=147,rooty=100); self.assertGreaterEqual(a.cfg['column_widths']['mini']['price'],30); self.assertEqual(mm.load_config()['column_widths'],a.cfg['column_widths']); self.assertFalse(a.column_dragging)
    def test_key_save_and_remove_mock_no_json_secret(self):
        a=self.app
        with patch.object(cs,'available',return_value=True),patch.object(cs,'write') as write,patch.object(cs,'delete') as delete,patch.object(mm.messagebox,'askyesno',return_value=True):
            w=a.settings(); self.root.update(); nb=next(x for x in children(w) if isinstance(x,ttk.Notebook)); market=nb.nametowidget(nb.tabs()[0]); entry=next(x for x in market.winfo_children() if isinstance(x,ttk.Entry)); entry.insert(0,'dummy-secret'); self.button(market,'安全保存金鑰').invoke(); write.assert_called_once_with('dummy-secret'); self.assertEqual(a.key_origin,'vault'); a.save(); self.assertNotIn('dummy-secret',mm.CONFIG.read_text()); self.button(market,'移除已存金鑰').invoke(); delete.assert_called_once(); self.assertEqual(a.key,''); w.destroy()
    def test_layout_only_export_merge_and_conflict(self):
        a=self.app; a.save_layout('工作'); path=mm.CONFIG.parent/'layouts.json'; a.export_layouts(path); raw=path.read_text(); self.assertNotIn('台積電',raw); self.assertNotIn('FUGLE_API_KEY',raw)
        a.cfg['layouts']['mini']={}; self.assertEqual(a.import_layouts(path),1); self.assertEqual(a.import_layouts(path),0)
        a.apply_preset('compact'); a.save_layout('工作'); before=a.cfg['layouts']['mini']['工作'].copy()
        with self.assertRaises(ValueError): a.import_layouts(path)
        self.assertEqual(a.cfg['layouts']['mini']['工作'],before)
