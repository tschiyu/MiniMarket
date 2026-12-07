import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from urllib.error import HTTPError, URLError
import tkinter as tk
import maintenance as m
import mini_market as mm


class PolicyTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        p=patch.object(mm,'CONFIG',Path(d.name)/'settings.json'); p.start(); self.addCleanup(p.stop)

    def test_retry_recovers(self):
        call=Mock(side_effect=[URLError('offline'),{'ok':True}]); sleep=Mock()
        self.assertEqual(m.retry_request(call,sleep),{'ok':True}); self.assertEqual(call.call_count,2); sleep.assert_called_once_with(.75)

    def test_retry_bounded(self):
        call=Mock(side_effect=TimeoutError()); sleep=Mock()
        with self.assertRaises(TimeoutError): m.retry_request(call,sleep)
        self.assertEqual(call.call_count,2)

    def test_no_retry_for_rate_limit_auth_or_bad_json(self):
        for error in (HTTPError('https://example.test',429,'',{},None),HTTPError('https://example.test',403,'',{},None),HTTPError('https://example.test',503,'',{'Retry-After':'60'},None),ValueError('invalid JSON')):
            call=Mock(side_effect=error); sleep=Mock()
            with self.assertRaises(type(error)): m.retry_request(call,sleep)
            self.assertEqual(call.call_count,1); sleep.assert_not_called()

    def test_backup_and_recovery(self):
        cfg=mm.default_config(); mm.save_config(cfg); cfg['alpha']=.8; mm.save_config(cfg)
        bak=mm.CONFIG.with_suffix('.json.bak'); self.assertEqual(m.read_json(bak)['alpha'],1)
        mm.CONFIG.write_text('{broken',encoding='utf8'); loaded=mm.load_config(); self.assertEqual(loaded['alpha'],1); self.assertTrue(mm.CONFIG_NOTICE); self.assertTrue(list(mm.CONFIG.parent.glob('settings.json.corrupt-*')))
        mm.save_config(loaded); self.assertEqual(mm.load_config(),loaded)

    def test_bad_primary_never_overwrites_backup(self):
        cfg=mm.default_config(); mm.save_config(cfg); cfg['alpha']=.8; mm.save_config(cfg)
        bak=mm.CONFIG.with_suffix('.json.bak'); original=bak.read_bytes(); mm.CONFIG.write_text('{}'); mm.save_config(cfg)
        self.assertEqual(bak.read_bytes(),original); self.assertTrue(list(mm.CONFIG.parent.glob('settings.json.corrupt-*')))

    def test_import_rejects_invalid_and_strips_unknown_keys(self):
        for bad in ({}, {'pages':[]},{'items':[['TW','2330','A'],['TW','2330','B']]},{'items':[], 'alerts':[{}]}, {'items':'abc'}):
            with self.assertRaises(ValueError): mm.validated_config(bad)
        cfg=mm.validated_config({'items':[['TW','2330','A']], 'FUGLE_API_KEY':'secret','geometry':'bad','top':'yes'})
        self.assertNotIn('FUGLE_API_KEY',cfg); self.assertEqual(cfg['geometry'],mm.DEFAULT['geometry']); self.assertIs(cfg['top'],True)

    def test_atomic_failure_retains_file(self):
        m.atomic_json(mm.CONFIG,{'a':1})
        with patch('maintenance.os.replace',side_effect=OSError('disk')):
            with self.assertRaises(OSError): m.atomic_json(mm.CONFIG,{'a':2})
        self.assertEqual(m.read_json(mm.CONFIG),{'a':1}); self.assertFalse(list(mm.CONFIG.parent.glob('*.tmp')))

    def test_release_numeric_version_and_trusted_url(self):
        request=Mock(return_value={'tag_name':'v2.10.0','html_url':'https://example.test'})
        self.assertEqual(m.check_release('owner/MiniMarket',request),('v2.10.0',True,'https://github.com/owner/MiniMarket/releases/latest'))
        self.assertGreater(m.version_tuple('v1.10.0'),m.version_tuple('v1.9.9')); self.assertEqual(m.version_tuple('v0.9'),(0,9,0))
        for bad in ('https://github.com/owner/repo','owner/..','a/b/c',''):
            with self.assertRaises(ValueError): m.repo_name(bad)
        with self.assertRaises(ValueError): m.check_release('owner/repo',Mock(return_value={'tag_name':'v2.0.0-rc1','prerelease':True}))

    def test_large_config_rejected(self):
        mm.CONFIG.write_bytes(b' '* (m.MAX_CONFIG+1))
        with self.assertRaises(ValueError): m.read_json(mm.CONFIG)


class GuiMaintenanceTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        for obj,key,val in [(mm,'CONFIG',Path(d.name)/'settings.json'),(mm.App,'refresh',lambda self:None)]:
            p=patch.object(obj,key,val); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.update(); self.addCleanup(self.app.close)

    def test_older_quote_cannot_replace_or_alert(self):
        a=self.app;k=('TW','2330'); now=time.time(); old=mm.result(100,0,0,now,'test'); a.quotes[k]=old
        q=mm.result(120,20,20,now-10,'test'); a.messages.put((a.generation,[(k,q,None)]))
        with patch.object(a,'evaluate_alerts') as alerts: a.drain(); alerts.assert_called_once_with([])
        self.assertEqual(a.quotes[k],old); self.assertIn(k,a.errors); self.assertEqual(a.failed_batches,1)
        a.messages.put((a.generation,[(k,mm.result(101,1,1,now+1,'test'),None)])); a.drain(); self.assertEqual(a.failed_batches,0); self.assertNotIn(k,a.errors)

    def test_export_import_gui(self):
        a=self.app; w=a.maintenance_settings(); self.root.update()
        path=mm.CONFIG.parent/'export.json'
        def buttons(parent):
            return [x for child in parent.winfo_children() for x in ([child] if isinstance(child,tk.Button) else buttons(child))]
        with patch('mini_market.filedialog.asksaveasfilename',return_value=str(path)),patch('mini_market.messagebox.showinfo'):
            next(x for x in buttons(w) if x.cget('text')=='匯出設定').invoke()
        original=m.read_json(path); original['alpha']=.75; m.atomic_json(path,original)
        with patch('mini_market.filedialog.askopenfilename',return_value=str(path)),patch('mini_market.messagebox.askyesno',return_value=True):
            next(x for x in buttons(w) if x.cget('text')=='匯入設定').invoke()
        self.assertEqual(a.cfg['alpha'],.75); self.assertTrue(mm.CONFIG.with_suffix('.json.preimport').exists()); self.assertFalse(w.winfo_exists())
