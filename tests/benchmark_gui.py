"""Optional repeatable mock GUI microbenchmark, no network or user settings.
Run from project root: python -m tests.benchmark_gui
For older baseline copy this file and run the same command.
"""
import json
import statistics
import tempfile
import time
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
import mini_market as mm


def measure(cycles=30, repetitions=3):
    cfg=mm.normalize_config({'items':[['TW',str(2000+i),f'模擬商品 {i+1}'] for i in range(10)],'mode':'mini','geometry':'950x550'})
    runs=[]; stable=[]
    for _ in range(repetitions):
        with tempfile.TemporaryDirectory() as tmp, patch.object(mm,'CONFIG',Path(tmp)/'settings.json'), patch.object(mm,'load_config',return_value=mm.normalize_config(cfg)),patch.object(mm.credentials,'initial_key',return_value=('', 'none')):
            root=tk.Tk(); app=mm.App(root,probation=True)
            try:
                ts=time.time()
                for i,item in enumerate(app.cfg['items']):
                    q=mm.result(100+i,1,1,ts,'Mock'); q['series']=[(ts-600,99+i),(ts-300,100+i),(ts,100+i)]; app.quotes[tuple(item[:2])]=q
                app.draw(); root.update_idletasks(); first=app.row_widgets[0]['widgets'][0]
                start=time.perf_counter()
                for j in range(cycles):
                    k=tuple(app.cfg['items'][j%10][:2]); app.quotes[k]['price']+=.01
                    app.draw(); root.update_idletasks()
                elapsed=time.perf_counter()-start
                runs.append(round(elapsed,4)); stable.append(bool(first.winfo_exists()))
            finally: app.close()
    return dict(version=mm.maint.VERSION,stocks=10,cycles=cycles,repetitions=repetitions,seconds=runs,median_seconds=round(statistics.median(runs),4),first_widget_survives=stable)

if __name__=='__main__': print(json.dumps(measure(),ensure_ascii=False,indent=2))
