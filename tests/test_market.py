import unittest
from unittest.mock import patch
from mini_market import parse_items, yahoo_parse, fugle_parse, fugle, fetch, epoch
class Tests(unittest.TestCase):
    def test_watchlist(self):
        self.assertEqual(parse_items('tw|2330|台積電\nFUT|TXF1!|台指期')[0][0],'TW')
        with self.assertRaises(ValueError): parse_items('TW|2330|A\nTW|2330|B')
    def test_yahoo(self):
        q=yahoo_parse({'chart':{'result':[{'meta':{'regularMarketPrice':105,'chartPreviousClose':100,'regularMarketTime':1700000000}}]}},'TW')
        self.assertEqual(q['pct'],5); self.assertIn('延遲',q['source'])
    def test_fugle(self):
        d={'lastPrice':23655,'change':15,'changePercent':.06,'lastTrade':{'time':1729574996621000},'symbol':'TXFC5'}
        q=fugle_parse(d,'夜盤'); self.assertAlmostEqual(q['ts'],1729574996.621,3)
    def test_session(self):
        with patch('mini_market.data_request',side_effect=[{'lastPrice':100,'lastTrade':{'time':1700000000000000}},{'lastPrice':102,'lastTrade':{'time':1700000200000000}}]):
            self.assertEqual(fugle('FUT','TXF1!','fake')['price'],102)
    def test_no_key(self):
        with self.assertRaisesRegex(ValueError,'API Key'): fetch(['FUT','TXF1!','台指期'],'')
if __name__=='__main__': unittest.main()
