"""Windows CI: bundled EXE handshake with isolated settings and no live quotes."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch
import maintenance as m
import mini_market as mm
import update_health as h
import updater as u
import windows_integration as win


def main(executable):
    with tempfile.TemporaryDirectory(prefix='mm-frozen-health-') as directory:
        root=Path(directory); exe=root/u.EXE; shutil.copyfile(executable,exe)
        stage=root/(u.PREFIX+'smoke'); stage.mkdir()
        version=m.VERSION
        with patch.object(m,'VERSION','0.0.0'):
            data=h.make_manifest(stage,version,u.sha256(exe),'owner/MiniMarket')
        local=root/'local'; config=local/'MiniMarket'/'settings.json'
        m.atomic_json(config,mm.normalize_config({'items':[], 'update_on_start':False}))
        with patch.dict(os.environ,{'LOCALAPPDATA':str(local),'FUGLE_API_KEY':''}):
            gate=win.SingleInstance(h.GATE)
            if not gate.primary:
                gate.close(); raise RuntimeError('Unexpected existing update gate')
            job=None
            try:
                job=h.WindowsJob([exe,'--update-health',stage,data['token']],root)
                h.await_health(stage,data,job)
                assert h.matches(stage/h.HEALTH,data)
                assert m.read_json(config)['items']==[]
                m.atomic_json(stage/h.COMMIT,h.receipt(data)); gate.close()
                time.sleep(3)
                assert job.poll() is None, 'Frozen app exited after startup confirmation'
            finally:
                if job is not None:
                    try: job.stop()
                    finally: job.close()
                gate.close()
    print('Frozen EXE health handshake passed')

if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
