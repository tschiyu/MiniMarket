import json, tempfile, time, unittest, tkinter as tk
from pathlib import Path
from unittest.mock import patch
import mini_market as mm

class AlertTest(unittest.TestCase):
    def test_threshold_and_freshness(self):
        a={'status':'armed','direction':'above','target':100,'created':1000}
        q=mm.result(100,1,1,1010,'mock')
        self.assertTrue(mm.alert_matches(a,q,1020))
        self.assertFalse(mm.alert_matches(a,dict(q,price=99),1020))
        self.assertTrue(mm.alert_matches(dict(a,direction='below'),dict(q,price=99),1020))
        for bad in (None,dict(q,ts=None),dict(q,ts=1000),dict(q,ts=1030),dict(q,source='Fugle 試撮'),dict(q,source='Fugle 夜盤*')):
            self.assertFalse(mm.alert_matches(a,bad,1020))
        self.assertFalse(mm.alert_matches(a,q,3000))
        self.assertFalse(mm.alert_matches(dict(a,status='fired'),q,1020))
        self.assertFalse(mm.alert_matches(dict(a,status='paused'),q,1020))
    def test_config_migration_and_invalid(self):
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'):
            mm.CONFIG.write_text(json.dumps({'items':[['TW','2330','A']],'columns':{'mini':['time','time','xxx'],'ticker':['spark']},'font_size':100,'alerts':[{'target':'nan'}]}))
            c=mm.load_config(); self.assertEqual(c['columns']['mini'],['time']); self.assertEqual(c['columns']['ticker'],[]); self.assertEqual(c['font_size'],14); self.assertEqual(c['alerts'],[]); self.assertEqual(c['items'],[['TW','2330','A']]); self.assertEqual(c['columns']['full'],mm.DEFAULT_COLUMNS['full'])
    def test_alert_normalization(self):
        a={'id':'a','item':['TW','2330','A'],'target':100,'direction':'above','created':1000,'status':'fired','fired_at':1020,'fired_price':101,'fired_quote':1010,'fired_source':'mock'}
        self.assertEqual(mm.normalize_alerts([a,a,dict(a,id='b',target=-1)]),[a])

class V07GUI(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        p=patch.object(mm,'CONFIG',Path(d.name)/'settings.json'); p.start(); self.addCleanup(p.stop)
        p=patch.object(mm.App,'refresh',lambda self:None); p.start(); self.addCleanup(p.stop)
        self.root=tk.Tk(); self.a=mm.App(self.root); self.root.update(); self.addCleanup(self.a.close)
    def test_off_page_and_alias_and_oneshot(self):
        a=self.a; item=['TW','6202.TW','盛群']; rule=a.add_alert(item,'above',100,now=1000)
        self.assertIn(item,a.poll_items()); a.create_page('空頁'); self.assertEqual(a.poll_items(),[item]); a.add_item(['TW','6202','盛群']); self.assertEqual(len(a.poll_items()),1)
        q=mm.result(101,1,1,1010,'mock'); rows=[(('TW','6202'),q,None)]
        with patch.object(a,'notify_alerts') as notify:
            self.assertEqual(a.evaluate_alerts([(('TW','6202'),q,'error')],1020),[])
            self.assertEqual(a.evaluate_alerts(rows,1020),[rule]); self.assertEqual(a.evaluate_alerts(rows,1021),[]); notify.assert_called_once()
        self.assertEqual(mm.load_config()['alerts'][0]['status'],'fired'); self.assertEqual(mm.load_config()['alerts'][0]['fired_price'],101)
        a.remove_item(['TW','6202','盛群']); self.assertEqual(a.poll_items(),[])
        rule['status']='armed'; self.assertEqual(a.poll_items(),[item]); rule['status']='paused'; self.assertEqual(a.poll_items(),[])
        with self.assertRaises(ValueError): a.add_alert(item,'above','NaN')
    def test_custom_columns_all_modes_and_save(self):
        a=self.a; a.cfg['columns']={'mini':['price'],'full':['code','time'],'tiny':[],'ticker':['code']}; a.cfg['font_size']=12; a.cfg['row_padding']=4; a.draw(); self.root.update()
        row=a.row_widgets[0]['widgets']; self.assertEqual(len(row),4); self.assertFalse(any(isinstance(w,tk.Canvas) for w in row)); self.assertIn('12',str(row[1].cget('font'))); a.set_row_hover(0); self.assertEqual(a.row_widgets[0]['delete'].cget('text'),'×')
        before=a.cfg['items'][:]; a.move_item(0,1); self.assertEqual(a.cfg['items'][1],before[0]); a.set_mode('full'); self.assertEqual(len(a.row_widgets[0]['widgets']),5)
        a.set_mode('tiny'); self.assertEqual(len([w for w in a.body.winfo_children() if isinstance(w,tk.Label)]),1)
        a.set_mode('ticker'); self.root.update(); texts=[a.ticker_canvas.itemcget(i,'text') for i in a.ticker_canvas.find_withtag('quote_0') if a.ticker_canvas.type(i)=='text']; self.assertTrue(any(a.cfg['items'][0][1]==x for x in texts)); self.assertEqual(mm.load_config()['columns'],a.cfg['columns'])
    def test_display_dialog_reset_apply(self):
        a=self.a; a.cfg['columns']['mini']=[]; w=a.display_settings(); self.root.update(); buttons=[v for f in w.winfo_children() for v in f.winfo_children() if isinstance(v,tk.Button)]
        next(b for b in buttons if b.cget('text')=='恢復預設').invoke(); next(b for b in buttons if b.cget('text')=='套用並儲存').invoke(); self.assertEqual(a.cfg['columns'],mm.DEFAULT_COLUMNS); self.assertFalse(w.winfo_exists())
    def test_manager_and_notification(self):
        a=self.a; rule=a.add_alert(a.cfg['items'][0],'below',100,now=1000); w=a.alert_manager(); self.root.update(); self.assertTrue(a.alert_tree.exists(rule['id']))
        a.alert_tree.selection_set(rule['id']); buttons=[v for f in w.winfo_children() for v in f.winfo_children() if isinstance(v,tk.Button)]; next(b for b in buttons if b.cget('text')=='暫停').invoke(); self.assertEqual(rule['status'],'paused'); next(b for b in buttons if b.cget('text')=='重新啟用').invoke(); self.assertEqual(rule['status'],'armed'); rule['created']=1000
        a.evaluate_alerts([(tuple(rule['item'][:2]),mm.result(99,-1,-1,1010,'mock'),None)],1020); self.root.update(); self.assertEqual(rule['status'],'fired'); self.assertTrue(any(isinstance(x,tk.Toplevel) and 'Mini Market 到價通知'==x.title() for x in self.root.winfo_children())); next(b for b in buttons if b.cget('text')=='刪除規則').invoke(); self.assertEqual(a.cfg['alerts'],[])
