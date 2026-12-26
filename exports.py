"""XLSX generator for the dashboard's filtered analysis."""
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from analytics import analyze, selected, total_cost, decimal, label, ranking, DIMENSIONS, today_jakarta

def workbook_bytes(d,start=None,end=None,min_days=90,group='customer'):
 result=analyze(d['rows'],start,end,min_days,group)
 end=end or today_jakarta()
 rows=selected(d['rows'],start,end)
 w=Workbook(); sh=w.active; sh.title='Ringkasan'
 for row in [
  ['Parameter','Nilai'],
  ['Perusahaan',d['company']],['Dari tanggal',start.isoformat() if start else 'Awal data'],['Sampai tanggal',end.isoformat()],
  ['Penjualan',result['totals']['sales']],['Faktur unik',result['totals']['invoices']],['Pelanggan unik periode',result['totals']['customers']],['Jenis barang',result['totals']['items']],
  ['Minimum hari tidak belanja',min_days],['Pelanggan dorman',result['dormant_count']],['Histori transaksi pertama',result['history_first']],['Histori transaksi terakhir',result['history_last']],
  ['Baris tanpa HPP',result['missing_cost_rows']],['Definisi nilai terakhir','Total seluruh faktur pada hari pembelian terakhir'],
  ['Cakupan dorman','Seluruh histori impor hingga tanggal akhir, termasuk sebelum tanggal awal'],
 ]: sh.append(row)
 s=w.create_sheet('Detail'); s.append(['Faktur','Tanggal','Barang','Kuantitas','Unit','Jumlah','Kota','Salesman','Pelanggan','Kategori','Tipe','HPP Total','Laba Kotor'])
 for x in rows:
  cost=total_cost(x)
  s.append([label(x,i) if i in (6,7,9,10) else x[i] for i in range(11)]+[float(cost) if cost is not None else None,float(decimal(x[5])-cost) if cost is not None else None])
 for name,i in DIMENSIONS:
  sh=w.create_sheet(name); sh.append([name,'Jumlah'])
  for k,v in ranking(rows,i): sh.append([k,float(v)])
 sh=w.create_sheet('Customer Dorman'); sh.append(['Pelanggan','Tanggal terakhir','Hari tidak belanja','Penjualan hari terakhir','Faktur hari terakhir'])
 for x in result['dormant']: sh.append([x['customer'],x['date'],x['days'],x['sales'],x['invoices']])
 sh=w.create_sheet('Laba Kotor Terendah'); sh.append(['Pelanggan' if group=='customer' else 'Barang','Penjualan','HPP Total','Laba Kotor'])
 for x in result['profit']: sh.append([x['name'],x['sales'],x['hpp'],x['gross_profit']])
 if result['missing_cost_rows']: sh.append(['Tidak dihitung: terdapat baris tanpa HPP'])
 for sh in w:
  sh.freeze_panes='A2';sh.auto_filter.ref=sh.dimensions
  for row in sh:
   for cell in row:
    if cell.data_type=='f': cell.data_type='s'
    if cell.row==1: cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='D71949')
    elif isinstance(cell.value,(float,int)): cell.number_format='#,##0.00' if isinstance(cell.value,float) else '#,##0'
  for col in sh.columns: sh.column_dimensions[col[0].column_letter].width=min(55,max(15,max(len(str(c.value or '')) for c in col)+2))
 b=BytesIO();w.save(b);b.seek(0);return b
