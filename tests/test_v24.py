import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import tkinter as tk

import maintenance as m
import mini_market as mm
import updater as u
import update_health as h
from tests.test_updater import pe


class HealthPolicyTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name); self.target=self.root/u.EXE
        self.target.write_bytes(pe(b'old')); self.old=self.target.read_bytes()
        self.stage=self.root/(u.PREFIX+'test'); self.stage.mkdir()
        (self.stage/u.EXE).write_bytes(pe(b'new')); self.digest=u.sha256(self.stage/u.EXE)
        self.data=h.make_manifest(self.stage,'v2.7.0',self.digest,'owner/MiniMarket')
        self.config=self.root/'local'/'settings.json'; self.config.parent.mkdir()
        self.config.write_bytes(b'{"old": 1}'); self.prior=self.config.read_bytes()
        self.process=Mock(); self.process.poll.return_value=None

    def result(self): return m.read_json(self.config.parent/h.HISTORY)['status']
    def run_install(self, launch=None, wait=None, replace=os.replace):
        return u.install_transaction(self.stage,self.target,self.digest,self.config,
            launch=launch or Mock(return_value=self.process), wait=wait or (lambda *args:None),replace=replace)
    def healthy(self,*args): m.atomic_json(self.stage/h.HEALTH,h.receipt(self.data))
    def test_commit_only_matching_health(self):
        launch=Mock(return_value=self.process)
        backup=self.run_install(launch, self.healthy)
        self.assertEqual(self.result(),'healthy'); self.assertTrue(h.matches(self.stage/h.COMMIT,self.data))
        self.assertEqual(backup.read_bytes(),self.old); self.assertEqual(u.sha256(self.target),self.digest)
        self.process.stop.assert_not_called(); self.process.close.assert_called_once()
        self.assertEqual(launch.call_args.args[0][1],'--update-health')
    def test_wrong_token_rolls_back(self):
        m.atomic_json(self.stage/h.HEALTH,dict(token='wrong',version='2.7.0'))
        with self.assertRaises(u.UpdateRolledBack): self.run_install()
        self.assertEqual(self.result(),'rolled-back'); self.assertEqual(self.target.read_bytes(),self.old)
        self.assertFalse((self.stage/h.COMMIT).exists())
    def test_crash_restores_settings_and_backup_absence(self):
        def launch(*args):
            self.config.write_text('{"new": 1}'); self.config.with_suffix('.json.bak').write_text('new')
            self.process.poll.return_value=1; return self.process
        with self.assertRaises(u.UpdateRolledBack): self.run_install(launch, h.await_health)
        self.assertEqual(self.config.read_bytes(),self.prior); self.assertFalse(self.config.with_suffix('.json.bak').exists())
        self.assertEqual(self.target.read_bytes(),self.old); self.process.stop.assert_called_once()
    def test_timeout_restores_both_settings(self):
        bak=self.config.with_suffix('.json.bak'); bak.write_bytes(b'{"previous": 1}')
        def timeout(*args):
            self.config.write_text('broken'); bak.write_text('new'); raise TimeoutError()
        with self.assertRaises(u.UpdateRolledBack): self.run_install(wait=timeout)
        self.assertEqual(self.config.read_bytes(),self.prior); self.assertEqual(bak.read_bytes(),b'{"previous": 1}')
        self.assertEqual(m.read_json(self.config.parent/h.HISTORY)['reason'],'startup-timeout')
    def test_launch_failure_rolls_back(self):
        with self.assertRaises(u.UpdateRolledBack): self.run_install(launch=Mock(side_effect=OSError()))
        self.assertEqual(self.result(),'rolled-back'); self.assertEqual(self.target.read_bytes(),self.old)
    def test_backup_failure_keeps_old_exe(self):
        with patch('update_health.snapshot',side_effect=OSError()):
            with self.assertRaises(u.UpdateUnchanged): self.run_install()
        self.assertEqual(self.target.read_bytes(),self.old); self.assertEqual(self.result(),'unchanged')
    def test_bad_digest_keeps_old_exe(self):
        (self.stage/u.EXE).write_bytes(pe(b'corrupt'))
        with self.assertRaises(u.UpdateUnchanged): self.run_install()
        self.assertEqual(self.target.read_bytes(),self.old)
    def test_rollback_blocked_retains_recovery_material(self):
        def replace(src,dst):
            if Path(src).name=='previous.tmp' and Path(dst)==self.target: raise PermissionError()
            os.replace(src,dst)
        with self.assertRaisesRegex(RuntimeError,'手動復原'): self.run_install(replace=replace)
        self.assertEqual(self.result(),'manual-recovery'); self.assertEqual(self.target.with_name(u.EXE+'.bak').read_bytes(),self.old)
        u.cleanup_stages(self.target,now=10**11); self.assertTrue(self.stage.exists())
    def test_health_timeout_fake_clock(self):
        tick=[0.]
        with self.assertRaises(TimeoutError): h.await_health(self.stage,self.data,self.process,timeout=1,clock=lambda:tick[0],sleep=lambda n:tick.__setitem__(0,tick[0]+n))
    def test_health_args_require_version_token_and_sibling(self):
        args=['--update-health',str(self.stage),self.data['token']]
        with self.assertRaises(ValueError): h.startup_transaction(args,self.target)
        with patch.object(m,'VERSION','2.7.0'):
            self.assertEqual(h.startup_transaction(args,self.target)[1],self.data)
            with self.assertRaises(ValueError): h.startup_transaction(args[:-1]+['wrong'],self.target)
            with self.assertRaises(ValueError): h.startup_transaction(args,self.root/'else'/u.EXE)
    def test_commit_cleanup_after_day(self):
        self.run_install(wait=self.healthy)
        u.cleanup_stages(self.target,now=10**11); self.assertFalse(self.stage.exists())
        self.assertTrue(self.target.with_name(u.EXE+'.bak').exists())
    def test_failed_release_blocks_automatic_retry_only_for_same_repo_version(self):
        h.record(self.config,self.data,'rolled-back','startup-timeout')
        self.assertTrue(h.failed_release(self.config,'OWNER/minimarket','V2.7.0'))
        self.assertFalse(h.failed_release(self.config,'owner/MiniMarket','v2.7.1'))
        self.assertFalse(h.failed_release(self.config,'else/MiniMarket','v2.7.0'))
        self.assertFalse(h.incomplete_update(self.config))
        h.record(self.config,self.data,'testing')
        self.assertTrue(h.incomplete_update(self.config))
    def test_no_previous_settings_restores_absence(self):
        self.config.unlink()
        def fail(*args): self.config.write_text('{}'); raise TimeoutError()
        with self.assertRaises(u.UpdateRolledBack): self.run_install(wait=fail)
        self.assertFalse(self.config.exists())


class HealthGuiTest(unittest.TestCase):
    def test_probation_does_not_poll_or_start_updates(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        with patch.object(mm,'CONFIG',Path(tmp.name)/'settings.json'), patch.object(mm.App,'refresh') as refresh:
            root=tk.Tk(); app=mm.App(root,probation=True)
            try:
                root.update(); refresh.assert_not_called(); self.assertIsNone(app.drain_job)
                self.assertIsNone(app.startup_update_job)
                app.start_runtime(check_update=False); refresh.assert_called_once()
                self.assertIsNotNone(app.drain_job); self.assertIsNone(app.startup_update_job)
            finally: app.close()
    def test_active_update_gate_blocks_normal_start(self):
        gate=Mock(primary=False)
        with patch.object(mm.sys,'platform','win32'),patch.object(mm.win,'SingleInstance',return_value=gate),patch.object(mm.tk,'Tk') as tkroot,patch.object(sys,'argv',['mini_market.py']):
            self.assertEqual(mm.main(),1); tkroot.assert_not_called(); gate.close.assert_called_once()


@unittest.skipUnless(sys.platform=='win32','Windows Job Object required')
class HealthNativeTest(unittest.TestCase):
    def test_job_launch_and_stop(self):
        with tempfile.TemporaryDirectory() as temp:
            job=h.WindowsJob([sys.executable,'-c','import time; time.sleep(60)'],Path(temp))
            try:
                self.assertIsNone(job.poll()); job.stop(); self.assertIsNotNone(job.poll())
            finally: job.close()
