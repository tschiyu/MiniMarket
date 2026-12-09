import hashlib
import io
import os
from pathlib import Path
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

import updater as u
import maintenance as m
import mini_market as mm


def pe(extra=b''):
    header=bytearray(88); header[:2]=b'MZ'; header[60:64]=(64).to_bytes(4,'little'); header[64:70]=b'PE\0\0\x64\x86'; header[86:88]=(2).to_bytes(2,'little')
    return bytes(header)+extra


def info(tag='v2.7.0'):
    base='https://github.com/owner/MiniMarket/releases/download/'+tag+'/'
    data=pe(b'new'); digest=hashlib.sha256(data).hexdigest(); sums=(digest+'  MiniMarket.exe\n').encode()
    assets=[dict(name=n,size=len(b),state='uploaded',browser_download_url=base+n,digest='sha256:'+hashlib.sha256(b).hexdigest()) for n,b in ((u.EXE,data),(u.SUM,sums))]
    return dict(tag_name=tag,assets=assets,draft=False,prerelease=False),data,sums


class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); self.target=self.root/u.EXE; self.target.write_bytes(pe(b'old'))
    def test_release_assets_and_version(self):
        raw,_,_=info(); r=u.release_info('owner/MiniMarket',Mock(return_value=raw)); self.assertTrue(r['newer']); self.assertEqual(set(r['assets']),{u.EXE,u.SUM})
        raw['tag_name']='v'+m.VERSION; self.assertFalse(u.release_info('owner/MiniMarket',Mock(return_value=raw))['newer'])
    def test_uppercase_tag_preserves_download_path(self):
        for tag in ('V2.7.0','v2.7.0','2.7.0'):
            raw,_,_=info(tag); result=u.release_info('owner/MiniMarket',Mock(return_value=raw))
            self.assertTrue(result['newer']); self.assertEqual(result['tag'],tag)
            self.assertEqual(result['assets'][u.EXE]['url'],f'https://github.com/owner/MiniMarket/releases/download/{tag}/MiniMarket.exe')
        raw,_,_=info('V'+m.VERSION); self.assertFalse(u.release_info('owner/MiniMarket',Mock(return_value=raw))['newer'])
    def test_source_only_release_has_no_install_assets(self):
        raw,_,_=info('V2.7.0'); raw['assets']=[]
        result=u.release_info('owner/MiniMarket',Mock(return_value=raw)); self.assertTrue(result['newer']); self.assertEqual(result['assets'],{})
    def test_version_diagnostics(self):
        from urllib.error import HTTPError, URLError
        for bad in ('V2.7.0-rc1','v1..2',None,123):
            with self.assertRaisesRegex(ValueError,'不支援'): m.version_tuple(bad)
        self.assertIn('404',m.release_error(HTTPError('https://example.test',404,'Not Found',{},None)))
        self.assertIn('429',m.release_error(HTTPError('https://example.test',429,'Rate',{},None)))
        self.assertIn('網路',m.release_error(URLError('offline')))
        self.assertEqual(m.release_error(ValueError('不支援的正式版本標籤')),'不支援的正式版本標籤')
        with self.assertRaisesRegex(ValueError,'回應格式'): u.release_info('owner/MiniMarket',Mock(return_value=[]))
    def test_reject_prerelease_and_bad_asset(self):
        raw,_,_=info(); raw['prerelease']=True
        with self.assertRaises(ValueError): u.release_info('owner/MiniMarket',Mock(return_value=raw))
        raw['prerelease']=False; raw['assets'][0]['browser_download_url']='https://example.com/MiniMarket.exe'
        self.assertNotIn(u.EXE,u.release_info('owner/MiniMarket',Mock(return_value=raw))['assets'])
    def test_checksum_strict(self):
        _,_,s=info(); self.assertEqual(len(u.checksum(s.decode())),64)
        for bad in ('abc',s.decode()*2,s.decode().replace('MiniMarket.exe','other.exe')):
            with self.assertRaises(ValueError): u.checksum(bad)
    def test_host_allowlist(self):
        for bad in ('http://github.com/a','https://github.com.evil.com/a','https://user@github.com/a','https://github.com:444/a'):
            with self.assertRaises(ValueError): u.allowed_url(bad)
        self.assertEqual(u.allowed_url('https://release-assets.githubusercontent.com/a'),'https://release-assets.githubusercontent.com/a')
    def test_stream_download_size_and_digest(self):
        class Response(io.BytesIO):
            def geturl(self): return 'https://github.com/a'
        payload=b'abc'; asset=dict(url='https://github.com/a',size=3,digest=hashlib.sha256(payload).hexdigest())
        self.assertEqual(u.download(asset,self.root/'ok',5,Mock(open=Mock(return_value=Response(payload)))),asset['digest'])
        with self.assertRaises(ValueError): u.download(asset,self.root/'bad',5,Mock(open=Mock(return_value=Response(b'abcd'))))
        with self.assertRaises(ValueError): u.download(asset,self.root/'bad2',5,Mock(open=Mock(return_value=Response(b'xxx'))))
    def prepared(self, corrupt=False):
        raw,data,sums=info(); release=u.release_info('owner/MiniMarket',Mock(return_value=raw))
        def fetch(a,p,limit):
            b=sums if p.name==u.SUM else (data+b'x' if corrupt else data); p.write_bytes(b); return hashlib.sha256(b).hexdigest()
        return u.prepare(release,self.target,fetch)
    def test_prepare_and_install(self):
        old=self.target.read_bytes(); stage,digest=self.prepared(); self.assertEqual((stage/u.HELPER).read_bytes(),old)
        launch=Mock(); backup=u.install(stage,self.target,digest,launch=launch,replace=os.replace)
        self.assertEqual(backup.read_bytes(),old); self.assertEqual(u.sha256(self.target),digest); launch.assert_called_once_with([self.target],self.target.parent)
    def test_corrupt_download_never_changes_target(self):
        old=self.target.read_bytes()
        with self.assertRaises(ValueError): self.prepared(True)
        self.assertEqual(self.target.read_bytes(),old); self.assertFalse(list(self.root.glob(u.PREFIX+'*')))
    def test_launch_failure_rollback(self):
        old=self.target.read_bytes(); stage,digest=self.prepared(); launch=Mock(side_effect=[OSError('launch'),None])
        with self.assertRaisesRegex(RuntimeError,'已還原'): u.install(stage,self.target,digest,launch=launch,replace=os.replace)
        self.assertEqual(self.target.read_bytes(),old); self.assertEqual(launch.call_count,2)
    def test_locked_target_untouched(self):
        old=self.target.read_bytes(); stage,digest=self.prepared()
        def replace(src,dst):
            if dst==self.target: raise PermissionError('locked')
            os.replace(src,dst)
        launch=Mock()
        with self.assertRaises(PermissionError): u.install(stage,self.target,digest,launch=launch,replace=replace)
        self.assertEqual(self.target.read_bytes(),old); launch.assert_not_called()
    def test_recheck_before_install(self):
        stage,digest=self.prepared(); old=self.target.read_bytes(); (stage/u.EXE).write_bytes(pe(b'bad'))
        with self.assertRaises(ValueError): u.install(stage,self.target,digest,launch=Mock(),replace=os.replace)
        self.assertEqual(self.target.read_bytes(),old)
    def test_settings_migration(self):
        self.assertFalse(mm.normalize_config({'items':[]})['update_on_start']); self.assertTrue(mm.normalize_config({'items':[],'update_on_start':True,'update_repo':'a/b'})['update_on_start'])
        self.assertFalse(mm.normalize_config({'items':[],'update_on_start':'true'})['update_on_start'])
    def test_cleanup_keeps_unrecognized_files(self):
        stage,digest=self.prepared(); unknown=self.root/(u.PREFIX+'unknown'); unknown.mkdir(); (unknown/'personal.txt').write_text('keep'); u.cleanup_stages(self.target,now=10**11)
        self.assertFalse(stage.exists()); self.assertTrue((unknown/'personal.txt').exists())

class UpdateGuiTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        for obj,key,value in ((mm,'CONFIG',Path(tmp.name)/'settings.json'),(mm.App,'refresh',lambda self:None)):
            p=patch.object(obj,key,value); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.app=mm.App(self.root); self.root.update(); self.addCleanup(self.app.close)
        self.release=u.release_info('owner/MiniMarket',Mock(return_value=info()[0]))
    def pump(self):
        deadline=time.monotonic()+3
        while self.app.update_busy and time.monotonic()<deadline:
            self.root.update(); time.sleep(.02)
        self.assertFalse(self.app.update_busy)
    def test_source_mode_only_opens_release(self):
        with patch('updater.release_info',return_value=self.release),patch('updater.executable_supported',return_value=False),patch('mini_market.messagebox.askyesno',return_value=True),patch('mini_market.webbrowser.open') as browser,patch('updater.prepare') as prep:
            self.app.check_for_update('owner/MiniMarket'); self.pump()
            browser.assert_called_once_with(self.release['url']); prep.assert_not_called()
    def test_missing_assets_explained(self):
        release=dict(self.release,assets={})
        with patch('updater.release_info',return_value=release),patch('updater.executable_supported',return_value=True),patch('mini_market.messagebox.askyesno',return_value=False) as prompt,patch('updater.prepare') as prep:
            self.app.check_for_update('owner/MiniMarket'); self.pump(); prep.assert_not_called()
            self.assertIn('SHA256SUMS.txt',prompt.call_args.args[1]); self.assertIn('MiniMarket.exe',prompt.call_args.args[1])
    def test_user_declines_install(self):
        with patch('updater.release_info',return_value=self.release),patch('updater.executable_supported',return_value=True),patch('mini_market.messagebox.askyesno',return_value=False),patch('updater.prepare') as prep:
            self.app.check_for_update('owner/MiniMarket'); self.pump(); prep.assert_not_called()
    def test_confirmed_update_launches_helper(self):
        stage=mm.CONFIG.parent/'stage'; expected='0'*64
        with patch('updater.release_info',return_value=self.release),patch('updater.executable_supported',return_value=True),patch('mini_market.messagebox.askyesno',return_value=True),patch('updater.prepare',return_value=(stage,expected)) as prep,patch('updater.start_helper') as helper,patch.object(self.app,'close') as close:
            self.app.check_for_update('owner/MiniMarket'); self.pump(); prep.assert_called_once(); helper.assert_called_once(); close.assert_called_once()

if __name__=='__main__': unittest.main()
