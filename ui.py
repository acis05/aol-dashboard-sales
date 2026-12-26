"""Server-rendered admin/dashboard views. No database access in presentation."""
from datetime import date, datetime
from html import escape
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
ADMIN_LINK = '<a href="/admin"><span class="nav-glyph" aria-hidden="true">⚙</span>Admin Pelanggan</a>'
STATUSES = {
    'all':'Semua status', 'active':'Aktif', 'inactive':'Belum aktif / nonaktif', 'expired':'Kedaluwarsa'
}

BRAND = '<a class="brand" href="/" aria-label="Sales BI"><span class="brand-mark" aria-hidden="true"><span class="brand-bars"><i></i><i></i><i></i></span></span><span class="brand-text">Sales BI<span>Analytics</span></span></a>'

def base_template(filename: str) -> str:
    return (ROOT / filename).read_text(encoding='utf-8').replace(
        '/* THEME_CSS */', (ROOT / 'theme.css').read_text(encoding='utf-8')).replace('<!-- BRAND -->', BRAND)

def dashboard_html(is_admin: bool) -> str:
    return base_template('dashboard.html').replace('<!-- ADMIN_NAV -->', ADMIN_LINK if is_admin else '')

def auth_html(title: str, content: str) -> str:
    values={'AUTH_TITLE':escape(title), 'AUTH_CONTENT':content}
    return re.sub(r'<!-- ([A-Z_]+) -->',lambda m: values.get(m[1],m[0]),base_template('auth.html'))

def customer_status(user, today: date) -> str:
    if not user['active']:
        return 'inactive'
    if user['expires'] is not None and user['expires'] < today:
        return 'expired'
    return 'active'

def customer_card(user, today: date) -> str:
    state = customer_status(user, today)
    color = {'active':' on', 'expired':' expired', 'inactive':''}[state]
    uid = int(user['id'])
    expiry = user['expires'].isoformat() if user['expires'] else ''
    return f'''<article class="customer"><div>
    <h3>{escape(user['company'])}</h3><div class="email">{escape(user['email'])}</div>
    <span class="status{color}">{STATUSES[state]}</span></div>
    <form class="account-actions" method="post" action="/admin/{uid}">
    <label>Berlaku sampai<input type="date" name="expires" value="{escape(expiry)}"></label>
    <button class="primary" type="submit" name="action" value="activate">Aktifkan / Perpanjang</button>
    <button class="danger" type="submit" name="action" value="disable">Nonaktifkan</button>
    </form></article>'''

def admin_html(users, today: date, q: str = '', status: str = 'all') -> str:
    if status not in STATUSES:
        status = 'all'
    q = q.strip()[:250]
    counts = {k:0 for k in ('active','inactive','expired')}
    for u in users:
        counts[customer_status(u,today)] += 1
    needle = q.casefold()
    visible = [u for u in users if (status == 'all' or customer_status(u,today) == status)
               and (not needle or needle in u['company'].casefold() or needle in u['email'].casefold())]
    if not users:
        listing = '''<div class="empty-state"><span class="symbol">♧</span><h3>Belum ada akun pelanggan</h3>
        <p>Anda masuk sebagai administrator. Dashboard penjualan tetap dapat digunakan. Pelanggan baru perlu mendaftar dari halaman <a href="/register">/register</a> sebelum Anda dapat mengaktifkan akun mereka.</p>
        <a class="button-link" href="/dashboard">Buka Dashboard</a></div>'''
    elif not visible:
        listing = '<div class="empty-state"><h3>Tidak ada pelanggan yang sesuai filter</h3><p>Ubah kata pencarian atau status.</p><a href="/admin">Tampilkan semua pelanggan</a></div>'
    else:
        listing = f'<p class="filter-msg">Menampilkan {len(visible)} dari {len(users)} pelanggan</p>' + ''.join(customer_card(u,today) for u in visible)
    options = ''.join(f'<option value="{k}"{" selected" if k==status else ""}>{v}</option>' for k,v in STATUSES.items())
    values = {
        'COUNT_TOTAL':str(len(users)), 'COUNT_ACTIVE':str(counts['active']),
        'COUNT_INACTIVE':str(counts['inactive']), 'COUNT_EXPIRED':str(counts['expired']),
        'SEARCH':escape(q,quote=True), 'OPTIONS':options, 'LIST':listing,
    }
    # One-pass substitution avoids interpreting placeholder-shaped user text.
    return re.sub(r'<!-- ([A-Z_]+) -->', lambda m: values.get(m[1],m[0]),
                  base_template('admin.html'))
