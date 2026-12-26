"""Parser FastReport dan analisis penjualan. Tidak bergantung pada database."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from collections import defaultdict
from zoneinfo import ZoneInfo
import re
from lxml import html

MONTHS = {m: i+1 for i, m in enumerate('jan feb mar apr mei jun jul agu sep okt nop des'.split())}
MONTHS.update(may=5, aug=8, oct=10, nov=11, dec=12, ags=8)
DIMENSIONS = [('Pelanggan', 8), ('Barang', 2), ('Salesman', 7), ('Kota', 6), ('Kategori Barang', 9), ('Tipe Pelanggan', 10)]
PROFIT_GROUPS = {'customer': 8, 'item': 2}
DEFAULTS = {7: 'Tanpa Salesman', 9: 'Tanpa Kategori', 10: 'Tanpa Tipe', 6: 'Tanpa Kota'}

def today_jakarta():
    return datetime.now(ZoneInfo('Asia/Jakarta')).date()

def norm(text):
    return ' '.join(str('' if text is None else text).split())

def known(value):
    return norm(value) not in ('', '-', '–', '—')

def label(row, idx):
    return norm(row[idx]) if known(row[idx]) else DEFAULTS.get(idx, 'Tidak diketahui')

def decimal(value):
    result = Decimal(str(value).replace(',', '').strip())
    if not result.is_finite() or abs(result) > 10**15:
        raise ValueError('Nominal tidak valid')
    return result

def total_cost(row):
    """Legacy V1 datasets have 11 columns. None means unavailable, not zero."""
    if len(row) <= 11 or row[11] is None or not known(row[11]):
        return None
    return decimal(row[11])

def parse(raw):
    doc = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    headers = doc.xpath('//td[@class="s4"]')
    if not headers:
        raise ValueError('Header tidak ditemukan')
    names = [norm(x.text_content()).lower() for x in headers[0].getparent().xpath('./td[@class="s4"]')]
    required = ['no. faktur', 'tgl faktur', 'keterangan barang', 'kuantitas', 'unit 1 barang', 'jumlah', 'kota pelanggan', 'nama penjual', 'nama pelanggan']
    idx = [names.index(n) for n in required]
    cat = next((i for i,n in enumerate(names) if 'kategori barang' in n), None)
    typ = next((i for i,n in enumerate(names) if 'tipe pelanggan' in n or 'type pelanggan' in n), None)
    # HPP is assumed a line total, NOT unit cost, in explicitly named columns.
    cost_names = {'hpp', 'total hpp', 'jumlah hpp', 'hpp total', 'harga pokok penjualan', 'total harga pokok penjualan', 'total cogs', 'cogs', 'total cost', 'jumlah harga pokok', 'total harga pokok'}
    cost_matches = [i for i,n in enumerate(names) if n in cost_names]
    if len(cost_matches) > 1:
        raise ValueError('Beberapa kolom HPP ditemukan; sisakan satu kolom HPP total')
    cost = cost_matches[0] if cost_matches else None
    rows = []
    for tr in doc.xpath('//tr'):
        cells = [norm(t.text_content()) for t in tr.xpath('./td[not(@colspan) and (@class="s3" or @class="s6" or @class="s9" or @class="s10")]')]
        if len(cells) != len(names):
            continue
        x = [cells[i] for i in idx]
        d = re.fullmatch(r'(\d{1,2})\s+(\w+)\s+(\d{4})', x[1])
        if not d:
            continue
        x[1] = date(int(d[3]), MONTHS[d[2].lower()], int(d[1])).isoformat()
        x[5] = float(decimal(x[5]))
        hpp = None
        if cost is not None and known(cells[cost]):
            hpp = float(decimal(cells[cost]))
        x.extend([cells[cat] if cat is not None else '', cells[typ] if typ is not None else '', hpp])
        rows.append(x)
    if not rows:
        raise ValueError('Tidak ada transaksi')
    company = doc.xpath('//td[@class="s0"]')
    return norm(company[0].text_content()) if company else 'Accurate', rows

def selected(rows, start, end):
    a, b = start.isoformat() if start else '', end.isoformat() if end else ''
    return [r for r in rows if (not a or r[1] >= a) and (not b or r[1] <= b)]

def ranking(rows, idx):
    totals = defaultdict(Decimal)
    labels = {}
    for row in rows:
        name = label(row, idx)
        key = name.casefold() if idx == 8 else name
        labels.setdefault(key, name)
        totals[key] += decimal(row[5])
    return sorted(((labels[k],v) for k,v in totals.items()), key=lambda kv: (-kv[1], kv[0].casefold()))

def analyze(rows, start=None, end=None, min_days=90, group='customer'):
    """End date is an inclusive as-of date. Dormancy uses all uploaded history up to it."""
    end = end or today_jakarta()
    if start and start > end:
        raise ValueError('Tanggal awal melebihi tanggal akhir')
    if not 0 <= min_days <= 36500 or group not in PROFIT_GROUPS:
        raise ValueError('Parameter analisis tidak valid')
    r = selected(rows, start, end)
    history = selected(rows, None, end)
    # Count distinctly by nonempty customer name (case-insensitive; IDs are absent).
    def customer_key(row):
        return norm(row[8]).casefold() if known(row[8]) and known(row[0]) else None
    customers = {customer_key(x) for x in r} - {None}
    last = {}
    for x in history:
        key = customer_key(x)
        if not key:
            continue
        data = last.get(key)
        day = x[1]
        if data is None or day > data['date']:
            last[key] = {'customer': norm(x[8]), 'date': day, 'sales': decimal(x[5]), 'invoices': {x[0]}}
        elif day == data['date']:
            data['sales'] += decimal(x[5])
            data['invoices'].add(x[0])
    dormant = []
    for x in last.values():
        days = (end - date.fromisoformat(x['date'])).days
        if days >= min_days:
            dormant.append({'customer': x['customer'], 'date': x['date'], 'days': days, 'sales': float(x['sales']), 'invoices': len(x['invoices'])})
    dormant.sort(key=lambda x: (-x['days'], x['customer'].casefold()))
    incomplete = sum(total_cost(x) is None for x in r)
    gross = []
    if r and not incomplete:
        amounts = defaultdict(lambda: [Decimal(0), Decimal(0)])
        idx = PROFIT_GROUPS[group]
        names = {}
        for x in r:
            name = label(x, idx)
            key = name.casefold() if idx == 8 else name
            names.setdefault(key, name)
            val = amounts[key]
            val[0] += decimal(x[5])
            val[1] += total_cost(x)
        for k, (sales, hpp) in amounts.items():
            gross.append({'name': names[k], 'sales': float(sales), 'hpp': float(hpp), 'gross_profit': float(sales-hpp)})
        gross.sort(key=lambda x: (x['gross_profit'], x['name'].casefold()))
    rankings = []
    for name, idx in DIMENSIONS:
        all_groups = ranking(r, idx)
        top = all_groups[:10]
        # 10 named salesmen plus "Tanpa Salesman" if that bucket lies outside ranking.
        if idx == 7 and not any(k == 'Tanpa Salesman' for k,v in top):
            top += [pair for pair in all_groups if pair[0]=='Tanpa Salesman']
        rankings.append({'name':name, 'idx':idx, 'groups':[(k,float(v)) for k,v in top]})
    return {
        'period': {'start': start.isoformat() if start else None, 'end': end.isoformat()},
        'history_first': min((x[1] for x in history), default=None),
        'history_last': max((x[1] for x in history), default=None),
        'totals': {'sales':float(sum((decimal(x[5]) for x in r), Decimal(0))), 'invoices':len({x[0] for x in r if known(x[0])}), 'customers':len(customers), 'items':len({x[2] for x in r if known(x[2])}), 'rows':len(r)},
        'rankings':rankings,
        'dormant':dormant[:10], 'dormant_count':len(dormant), 'min_days':min_days,
        'profit':gross[:10], 'missing_cost_rows':incomplete, 'profit_group':group,
    }
