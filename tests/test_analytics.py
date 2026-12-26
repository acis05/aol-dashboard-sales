import unittest
from datetime import date
from analytics import analyze, parse
from exports import workbook_bytes
from openpyxl import load_workbook

def row(invoice, dt, customer, sales, cost=None, item='Barang A', salesman=''):
    return [invoice, dt, item, '1', 'pcs', sales, 'Jakarta', salesman, customer, 'Kategori', 'Tipe', cost]

class TestAnalytics(unittest.TestCase):
    def setUp(self):
        self.rows=[
            row('1','2026-01-01','A',100,80),
            row('1','2026-01-01','A',50,60),
            row('2','2026-01-01','A',25,0),
            row('3','2026-05-01','B',40,50),
            row('4','2026-05-20','b',60,55),
            row('5','2026-05-25','C',10,20),
            row('6','2026-06-01','D',100,90),
        ]
    def test_dates_and_customer_count(self):
        a=analyze(self.rows,date(2026,5,1),date(2026,5,31))
        self.assertEqual(a['totals']['customers'],2)
        self.assertEqual(a['totals']['invoices'],3)
        self.assertEqual(a['totals']['sales'],110)
        self.assertEqual(a['dormant_count'],1)
        self.assertEqual(a['dormant'][0]['customer'],'A')
        self.assertEqual(a['dormant'][0]['sales'],175)
        self.assertEqual(a['dormant'][0]['invoices'],2)
    def test_latest_date_and_returning_customer(self):
        a=analyze(self.rows,None,date(2026,6,1),0)
        b=next(x for x in a['dormant'] if x['customer']=='b')
        self.assertEqual((b['date'],b['sales']),('2026-05-20',60))
        self.assertEqual(a['totals']['customers'],4)
    def test_zero_cost_and_negative_profit(self):
        a=analyze(self.rows,None,date(2026,6,1))
        self.assertEqual(a['missing_cost_rows'],0)
        self.assertEqual(a['profit'][0]['gross_profit'],-10)
        self.assertEqual(next(x for x in a['profit'] if x['name']=='A')['hpp'],140)
        self.assertEqual(next(x for x in a['profit'] if x['name']=='A')['gross_profit'],35)
    def test_missing_and_legacy(self):
        legacy=self.rows[0][:11]
        a=analyze([legacy,*self.rows[1:]],None,date(2026,6,1))
        self.assertEqual(a['missing_cost_rows'],1)
        self.assertEqual(a['profit'],[])
    def test_excel(self):
        d={'company':'Test','rows':self.rows}
        b=workbook_bytes(d,date(2026,5,1),date(2026,5,31),90,'customer')
        w=load_workbook(b)
        self.assertEqual(w['Customer Dorman']['A2'].value,'A')
        self.assertEqual(w['Customer Dorman']['D2'].value,175)
        self.assertEqual(w['Laba Kotor Terendah']['D2'].value,-10)
        self.assertEqual(w['Detail'].max_row,4)
        self.assertEqual(w['Ringkasan']['B7'].value,2)
    def test_parser_with_and_without_cost(self):
        names=['No. Faktur','Tgl Faktur','Keterangan Barang','Kuantitas','Unit 1 Barang','Jumlah','Kota Pelanggan','Nama Penjual','Nama Pelanggan','Total HPP']
        vals=['F1','01 Jan 2026','X','2','pcs','1,000.50','Jakarta','','Customer','0']
        def report(names, vals):
            return ('<html><table><tr><td class="s0">Test</td></tr><tr>'+''.join('<td class="s4">'+x+'</td>' for x in names)+'</tr><tr>'+''.join('<td class="s6">'+x+'</td>' for x in vals)+'</tr></table></html>').encode()
        _,r=parse(report(names,vals));self.assertEqual(r[0][11],0)
        self.assertEqual(analyze(r,None,date(2026,1,1))['profit'][0]['gross_profit'],1000.50)
        _,r=parse(report(names[:-1],vals[:-1]));self.assertIsNone(r[0][11])
        # Unit cost not silently interpreted as line total.
        _,r=parse(report(names[:-1]+['HPP Satuan'],vals));self.assertIsNone(r[0][11])
if __name__=='__main__':unittest.main()
