"""CSRF origin validation, including custom HTTPS domains behind Railway's proxy.

Only explicitly trusted origins are allowed. Never infer trust from Host or
X-Forwarded-Host. Do not accept Origin: null or arbitrary cross-site forms.
"""
import os
from urllib.parse import urlsplit
from fastapi.responses import HTMLResponse

DEFAULT_CUSTOM_ORIGIN = 'https://pbi.aol-acis.id'
SAFE_METHODS = frozenset(('GET', 'HEAD', 'OPTIONS'))

def normalize_origin(value, *, config=False, referer=False):
    if not value or not isinstance(value, str):
        return None
    value = value.strip()
    if not value or value.lower() == 'null' or any(c.isspace() for c in value):
        return None
    if config and '://' not in value:
        value = 'https://' + value
    try:
        p = urlsplit(value)
        scheme = p.scheme.lower()
        host = p.hostname
        port = p.port
        if scheme not in ('http', 'https') or not host or p.username is not None or p.password is not None:
            return None
        if not (config or referer) and (p.path not in ('', '/') or p.query or p.fragment):
            return None
        if any(c in host for c in '\\%,*') or host.endswith('.'):
            return None
        if scheme == 'http' and host not in ('localhost', '127.0.0.1', '::1'):
            return None
        host = f'[{host}]' if ':' in host else host
        suffix = f':{port}' if port is not None and port != (443 if scheme == 'https' else 80) else ''
        return f'{scheme}://{host}{suffix}'
    except (ValueError, UnicodeError):
        return None

def allowed_origins():
    # Built-in trusted origin for this user's deployment. Set CUSTOM_DOMAIN to
    # another exact domain (or an empty value to disable it) when repurposing.
    values = [
        os.getenv('CUSTOM_DOMAIN', DEFAULT_CUSTOM_ORIGIN),
        os.getenv('PUBLIC_URL', ''),
        *os.getenv('ALLOWED_ORIGINS', '').split(','),
    ]
    return {origin for v in values if (origin := normalize_origin(v, config=True))}

def request_allowed(headers):
    # Browser-controlled Fetch Metadata adds a second CSRF check. Legitimate
    # same-origin submissions use "same-origin"; older clients may omit it.
    fetch_site = headers.get('sec-fetch-site', '').lower()
    if fetch_site in ('cross-site', 'same-site'):
        return False
    origin = headers.get('origin')
    if origin is not None:
        return normalize_origin(origin) in allowed_origins()
    # Some clients omit Origin. Only accept a Referer on an explicit trusted origin.
    return normalize_origin(headers.get('referer'), referer=True) in allowed_origins()

async def security_middleware(request, call_next):
    if request.method.upper() not in SAFE_METHODS and not request_allowed(request.headers):
        response = HTMLResponse(
            '<!doctype html><html lang="id"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Permintaan ditolak · Sales BI</title>'
            '<main style="font:16px system-ui;max-width:560px;margin:48px auto;padding:24px">'
            '<h1>Permintaan tidak diizinkan</h1>'
            '<p>Domain atau asal permintaan belum diizinkan. Buka ulang halaman login dari alamat resmi aplikasi.</p>'
            '<p>Jika masih gagal, hubungi admin untuk memeriksa pengaturan PUBLIC_URL dan CUSTOM_DOMAIN.</p>'
            '<a href="/login">Kembali ke login</a></main></html>', status_code=403)
    else:
        response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    # Unlike no-referrer, same-origin preserves the origin/referrer information
    # needed for legitimate form POSTs, but does not expose referrers off-site.
    response.headers['Referrer-Policy'] = 'same-origin'
    return response
