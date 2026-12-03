import unittest, tempfile, time, tkinter as tk
from pathlib import Path
from unittest.mock import patch
import mini_market as mm

class SearchTest(unittest.TestCase):
    def setUp(self): mm._catalog_cache.clear()
    def fake_request(self,url):
        if 'twse.com' in url: return [{'Code':'6202','Name':'盛群'},{'Code':'2330','Name':'台積電'},{'Code':'0050','Name':'元大台灣50'}]
        if 'tpex.org' in url: return [{'SecuritiesCompanyCode':'6488','CompanyName':'環球晶'}]
        raise OSError('mock network')
    def test_tw_code_name_otc_etf(self):
        with patch.object(mm,'data_request',side_effect=self.fake_request):
            for query,expected in [('6202','6202.TW'),('盛群','6202.TW'),('6488','6488.TWO'),('0050','0050.TW'),('6202.TW','6202.TW')]:
                rows,err=mm.search_symbols(query); self.assertEqual(rows[0][1],expected); self.assertFalse(err)
    def test_aliases(self):
        for query,sym in [('台指期','TXF1!'),('NVDA','NVDA'),('^IXIC','^IXIC')]:
            with patch.object(mm,'data_request',side_effect=self.fake_request):
                rows,_=mm.search_symbols(query); self.assertEqual(rows[0][1],sym)
    def test_us_search(self):
        d={'quotes':[{'symbol':'MSFT','shortname':'Microsoft','exchange':'NMS','quoteType':'EQUITY'},{'symbol':'MSFT.MX','exchange':'MEX','quoteType':'EQUITY'}]}
        with patch.object(mm,'data_request',return_value=d),patch.object(mm,'yahoo',side_effect=OSError):
            self.assertEqual(mm.search_symbols('Microsoft')[0],[['US','MSFT','Microsoft']])
    def test_direct_fallback(self):
        with patch.object(mm,'data_request',side_effect=OSError),patch.object(mm,'yahoo',return_value={'symbol':'6202.TW','name':'Holtek'}):
            rows,err=mm.search_symbols('6202'); self.assertEqual(rows[0][1],'6202.TW'); self.assertTrue(err)
    def test_duplicate_suffix(self):
        with self.assertRaises(ValueError): mm.parse_items('TW|6202|盛群\nTW|6202.TW|盛群')
    def test_preview_fields(self):
        q=mm.fugle_parse({'lastPrice':43.55,'previousClose':42.2,'highPrice':43.55,'lowPrice':42.3,'total':{'tradeVolume':462,'tradeValue':20000000}},'台股'); self.assertEqual(q['value'],20000000); self.assertEqual(q['high'],43.55)
        q=mm.yahoo_parse({'chart':{'result':[{'meta':{'regularMarketPrice':43.55,'chartPreviousClose':42.2,'regularMarketDayHigh':43.55,'regularMarketDayLow':42.3,'regularMarketVolume':462000}}]}},'TW'); self.assertIsNone(q['value']); self.assertEqual(q['volume'],462000)

class SearchGUI(unittest.TestCase):
    def test_search_add_persist_ticker(self):
        item=['TW','6202.TW','盛群']; q=mm.result(43.55,1.35,3.2,1700000000,'mock'); q.update(previous=42.2,high=43.55,low=42.3,volume=462000,value=20000000)
        with tempfile.TemporaryDirectory() as d, patch.object(mm,'CONFIG',Path(d)/'settings.json'),patch.object(mm.App,'refresh',lambda self:None),patch.object(mm,'search_symbols',return_value=([item],[])),patch.object(mm,'fetch',return_value=q):
            root=tk.Tk(); app=mm.App(root)
            try:
                root.update(); app.set_mode('ticker'); root.update(); w=app.search(); w.query.set('6202'); w.do_search()
                end=time.monotonic()+2
                while w.preview is None and time.monotonic()<end: root.update(); time.sleep(.01)
                self.assertEqual(w.name.cget('text'),'盛群'); self.assertEqual(w.price.cget('text'),'43.55'); self.assertEqual(w.cells['previous'].cget('text'),'42.2'); self.assertEqual(w.cells['volume'].cget('text'),'462,000')
                w.add_selected(); root.update(); self.assertIn(item,mm.load_config()['items']); self.assertEqual(app.cfg['mode'],'ticker'); self.assertIn(('TW','6202.TW'),app.quotes)
                w.add_selected(); self.assertIn('已在',w.status.cget('text')); self.assertEqual(app.cfg['items'].count(item),1); w.close()
            finally: app.close()
if __name__=='__main__': unittest.main()
