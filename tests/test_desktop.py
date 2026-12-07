"""Windows integration: policy and simulated tray/Tk tests, plus Windows kernel test."""
import json
import sys
import tempfile
import time
import tkinter as tk
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch
import mini_market as mm
import windows_integration as win

class DesktopPolicyTest(unittest.TestCase):
    def test_migration_and_normalization(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'):
            mm.CONFIG.write_text(json.dumps({'items':[['TW','2330','A']]}))
            c=mm.load_config(); self.assertEqual(c['desktop'],mm.DEFAULT_DESKTOP)
            c['desktop'].update(close_to_tray=True,startup_hidden=True); mm.save_config(c)
            self.assertEqual(mm.load_config()['desktop'],c['desktop'])
            self.assertEqual(mm.normalize_desktop({'close_to_tray':'true','minimize_to_tray':False}),dict(minimize_to_tray=False,close_to_tray=False,startup_hidden=False))

    def test_startup_commands(self):
        with tempfile.TemporaryDirectory(prefix='Mini Market ') as d:
            d=Path(d); exe=d/'Mini Market.exe'; script=d/'mini_market.py'; py=d/'python.exe'; pyw=d/'pythonw.exe'; pyw.touch()
            self.assertEqual(win.startup_command(executable=exe,frozen=True),f'"{exe.resolve()}" --startup')
            self.assertEqual(win.startup_command(executable=py,script=script,frozen=False),f'"{pyw.resolve()}" "{script.resolve()}" --startup')
            with self.assertRaises(ValueError): win.startup_command(executable=d/('x'*250),frozen=True)

    def test_registry_only_current_user_and_remove(self):
        fake=MagicMock(); fake.REG_SZ=1; fake.KEY_SET_VALUE=2
        key=fake.CreateKeyEx.return_value.__enter__.return_value
        with patch.dict(sys.modules,winreg=fake), patch.object(win,'startup_command',return_value='command --startup'):
            win.set_startup(True); fake.CreateKeyEx.assert_called_once_with(fake.HKEY_CURRENT_USER,win.RUN_KEY,0,fake.KEY_SET_VALUE)
            fake.SetValueEx.assert_called_once_with(key,win.RUN_VALUE,0,fake.REG_SZ,'command --startup')
            fake.QueryValueEx.return_value=('command --startup',1); self.assertEqual(win.get_startup(),'command --startup')
            fake.QueryValueEx.return_value=(1,4)
            with self.assertRaises(ValueError): win.get_startup()
            fake.QueryValueEx.side_effect=FileNotFoundError; self.assertIsNone(win.get_startup())
            win.set_startup(False); fake.DeleteValue.assert_called_once_with(fake.OpenKey.return_value.__enter__.return_value,win.RUN_VALUE)
            fake.DeleteValue.side_effect=FileNotFoundError; win.set_startup(False)

    def test_duplicate_main_without_creating_tk(self):
        instance=MagicMock(primary=False); gate=MagicMock(primary=True)
        with patch.object(mm.sys,'platform','win32'), patch.object(win,'SingleInstance',side_effect=lambda *a:gate if a else instance), patch.object(mm.tk,'Tk') as root:
            with patch.object(sys,'argv',['mini_market.py']): mm.main()
            instance.activate.assert_called_once(); instance.close.assert_called_once(); root.assert_not_called()
            instance.reset_mock()
            with patch.object(sys,'argv',['mini_market.py','--startup']): mm.main()
            instance.activate.assert_not_called(); instance.close.assert_called_once(); root.assert_not_called()

@unittest.skipUnless(sys.platform=='win32','requires Windows kernel')
class NativeWindowsTest(unittest.TestCase):
    def test_mutex_event_and_release(self):
        name=r'Local\MiniMarket.Test.'+uuid.uuid4().hex
        first=win.SingleInstance(name)
        try:
            self.assertTrue(first.primary); self.assertFalse(first.requested())
            second=win.SingleInstance(name)
            try:
                self.assertFalse(second.primary); second.activate(); self.assertTrue(first.requested()); self.assertFalse(first.requested())
            finally: second.close()
        finally: first.close()
        third=win.SingleInstance(name)
        try: self.assertTrue(third.primary)
        finally: third.close()

class FakeTray:
    def __init__(self,messages): self.messages=messages; self.ready=True; self.stopped=False; messages.put('ready')
    def stop(self): self.ready=False; self.stopped=True

class DesktopGUI(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        for obj,key,val in [(mm,'CONFIG',Path(d.name)/'settings.json'),(win,'WindowsTray',FakeTray),(mm.App,'refresh',lambda s:None)]:
            p=patch.object(obj,key,val); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.instance=MagicMock(); self.instance.requested.return_value=False
        self.a=mm.App(self.root,desktop=True,instance=self.instance); self.addCleanup(self.a.close); self.root.update(); self.poll()

    def poll(self):
        a=self.a
        if a.desktop_job is not None: self.root.after_cancel(a.desktop_job)
        a.desktop_poll()
        if not a.closing: self.root.update()

    def test_hide_restore_all_modes_and_rotation(self):
        a=self.a; a.cfg['rotation']['enabled']=True
        for mode in ('mini','full','tiny','ticker'):
            a.set_mode(mode); self.root.update(); a.reset_rotation(); a.hide_to_tray(); self.root.update()
            self.assertEqual(self.root.state(),'withdrawn'); self.assertIsNone(a.rotation_job); self.assertIsNone(a.ticker_job)
            a.draw(); a.render(); self.assertEqual(self.root.state(),'withdrawn')
            a.tray_messages.put('show'); self.poll(); self.assertEqual(self.root.state(),'normal'); self.assertEqual(a.cfg['mode'],mode); self.assertIsNotNone(a.rotation_job)
            if mode=='ticker': self.assertIsNotNone(a.ticker_job)

    def test_duplicate_activation_and_tray_failure_restore(self):
        a=self.a; a.hide_to_tray(); self.instance.requested.return_value=True; self.poll(); self.assertFalse(a.tray_hidden)
        self.instance.requested.return_value=False; a.hide_to_tray(); a.tray.ready=False; a.tray_messages.put('failed'); self.poll()
        self.assertFalse(a.tray_hidden); self.assertEqual(self.root.state(),'normal'); self.assertFalse(a.tray_ready)
        a.set_mode('ticker'); a.hide_to_tray(); self.assertFalse(a.tray_hidden)

    def test_close_policy_and_quit(self):
        a=self.a; self.assertFalse(a.cfg['desktop']['close_to_tray']); a.cfg['desktop']['close_to_tray']=True
        a.request_close(); self.assertTrue(a.tray_hidden); self.assertFalse(a.closing)
        a.tray_messages.put('quit'); self.poll(); self.assertTrue(a.closing); self.assertTrue(a.tray.stopped)

    def test_hidden_alert_remains_visible(self):
        a=self.a; rule=a.add_alert(['US','AAPL','Apple'],'above',100,now=time.time()-10); a.hide_to_tray()
        q=mm.result(105,2,2,time.time(),'test'); a.messages.put((a.generation,[(('US','AAPL'),q,None)])); a.drain(); self.root.update()
        self.assertEqual(rule['status'],'fired'); self.assertTrue(a.tray_hidden)
        pop=[w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel) and '到價通知' in w.title()]
        self.assertEqual(len(pop),1); self.assertFalse(pop[0].transient()); self.assertTrue(pop[0].winfo_ismapped())
        self.assertIsNotNone(a.timer); self.assertIsNotNone(a.drain_job)

    def test_settings_save_and_explicit_startup(self):
        a=self.a
        with patch.object(win,'get_startup',return_value=None),patch.object(win,'set_startup') as startup:
            w=a.desktop_settings(); self.root.update()
            boxes=[b for b in w.winfo_children() if isinstance(b,mm.ttk.Checkbutton)]; self.assertEqual(len(boxes),4)
            boxes[1].invoke(); boxes[2].invoke(); boxes[3].invoke()
            apply=next(b for f in w.winfo_children() for b in f.winfo_children() if isinstance(b,tk.Button) and b.cget('text')=='套用並儲存'); apply.invoke()
            startup.assert_called_once_with(True); self.assertTrue(mm.load_config()['desktop']['close_to_tray']); self.assertTrue(mm.load_config()['desktop']['startup_hidden'])

    def test_startup_hidden_only_after_ready(self):
        a=self.a; a.tray_ready=False; a.startup_pending=True; a.tray_messages.put('ready'); self.poll()
        self.assertTrue(a.tray_hidden); self.assertFalse(a.startup_pending)

    def test_open_editor_prevents_hide(self):
        a=self.a; w=a.settings(); self.root.update(); a.hide_to_tray(); self.assertFalse(a.tray_hidden); w.destroy(); a.hide_to_tray(); self.assertTrue(a.tray_hidden)
