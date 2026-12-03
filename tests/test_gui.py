"""Mock quote GUI smoke test. Requires a graphical display (or Xvfb)."""
import tempfile, time, tkinter as tk, unittest
from pathlib import Path
from unittest.mock import patch
import mini_market as mm

class GuiTest(unittest.TestCase):
    def test_ticker(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'), patch.object(mm.App,'refresh',lambda self:None):
            root=tk.Tk(); app=mm.App(root)
            try:
                root.update(); app.set_mode('ticker'); root.update()
                self.assertTrue(root.overrideredirect()); self.assertIsNotNone(app.ticker_job)
                self.assertGreater(app.ticker_canvas.winfo_width(),100)
                self.assertEqual(root.winfo_width(),760)
                def spin(seconds):
                    end=time.monotonic()+seconds
                    while time.monotonic()<end: root.update(); time.sleep(.01)
                spin(.15); self.assertGreater(app.ticker_offset,0)
                app.toggle_ticker_pause(); offset=app.ticker_offset; spin(.1); self.assertEqual(offset,app.ticker_offset)
                app.cfg['items']=[['TW','2330','台積電']]; app.quotes[('TW','2330')]=mm.result(1085,15,1.4,1700000000,'Yahoo 延遲/未保證'); app.errors[('TW','2330')]='測試'; app.draw(); root.update()
                texts=[app.ticker_canvas.itemcget(i,'text') for i in app.ticker_canvas.find_all() if app.ticker_canvas.type(i)=='text']
                self.assertTrue(any('台積電 * ~' in t for t in texts)); self.assertTrue(any('1,085' in t for t in texts))
                self.assertGreater(len(texts),4)
                app.toggle_ticker_pause(); app.ticker_offset=app.ticker_period-.1; app.draw(); spin(.12); self.assertLess(app.ticker_offset,app.ticker_period)
                app.cfg['ticker_width']=480; app.render(False); root.update(); self.assertEqual(root.winfo_width(),480)
                app.set_mode('full'); root.update(); self.assertFalse(root.overrideredirect()); self.assertIsNone(app.ticker_job)
                app.set_mode('ticker'); root.update(); app.save(); self.assertEqual(mm.load_config()['mode'],'ticker'); self.assertEqual(mm.load_config()['ticker_width'],480)
                app.close()
                root=tk.Tk(); app=mm.App(root); root.update(); self.assertTrue(root.overrideredirect()); self.assertEqual(root.winfo_width(),480)
            finally:
                if root.winfo_exists(): app.close()
if __name__=='__main__': unittest.main()
