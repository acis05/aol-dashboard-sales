import os, secrets, hashlib, hmac, io, re
from datetime import date, datetime, timezone
from contextlib import asynccontextmanager
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import FastAPI, Request, HTTPException, Form, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from analytics import parse, analyze
from exports import workbook_bytes
from html import escape
DB=os.environ.get('DATABASE_URL','')
def db(): return psycopg.connect(DB,row_factory=dict_row)
def password(p,s=None):
 s=s or secrets.token_hex(16); return s+':'+hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
def verify(p,h): return hmac.compare_digest(password(p,h.split(':')[0]),h)
def token(t): return hashlib.sha256(t.encode()).hexdigest()
@asynccontextmanager
async def lifespan(app):
 with db() as c:
  c.execute('''CREATE TABLE IF NOT EXISTS users(id bigserial primary key,email text unique not null, password text not null, company text not null, admin boolean not null default false, active boolean not null default false, expires date, created timestamptz default now()); CREATE TABLE IF NOT EXISTS sessions(token text primary key, user_id bigint references users on delete cascade, expires timestamptz not null); CREATE TABLE IF NOT EXISTS datasets(user_id bigint primary key references users on delete cascade, company text not null, filename text not null, rows jsonb not null, updated timestamptz default now()); CREATE TABLE IF NOT EXISTS audit(id bigserial primary key, admin_id bigint references users, user_id bigint references users, action text, created timestamptz default now());''')
  email=os.environ['ADMIN_EMAIL'].strip().lower(); p=os.environ['ADMIN_PASSWORD'];
  if len(p)<12: raise RuntimeError('ADMIN_PASSWORD minimal 12 karakter')
  c.execute('INSERT INTO users(email,password,company,admin,active) VALUES(%s,%s,%s,true,true) ON CONFLICT(email) DO NOTHING',(email,password(p),'Administrator'))
  if not c.execute('SELECT admin FROM users WHERE email=%s',(email,)).fetchone()['admin']: raise RuntimeError('Email admin sudah digunakan')
 yield
app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
@app.middleware('http')
async def security(r,call):
 if r.method=='POST':
  origin=r.headers.get('origin'); expected=os.environ.get('PUBLIC_URL','').rstrip('/')
  if not origin or origin.rstrip('/') != expected: return HTMLResponse('Origin tidak diizinkan',403)
 response=await call(r); response.headers['Cache-Control']='no-store'; response.headers['X-Content-Type-Options']='nosniff'; response.headers['X-Frame-Options']='DENY'; response.headers['Referrer-Policy']='no-referrer'; return response
def user(r,active=False,admin=False):
 t=r.cookies.get('session','')
 with db() as c: u=c.execute('SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token=%s AND s.expires>now()',(token(t),)).fetchone()
 if not u: raise HTTPException(401,'Silakan login')
 if admin and not u['admin']: raise HTTPException(403)
 if active and not (u['admin'] or (u['active'] and (u['expires'] is None or u['expires']>=datetime.now(timezone.utc).date()))): raise HTTPException(403,'Akun belum aktif atau kedaluwarsa')
 return u
def page(title,body): return HTMLResponse(f'''<!doctype html><html lang=id><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{title}</title><style>*{{box-sizing:border-box}}body{{font:15px system-ui;background:#eef3fa;color:#142b43;margin:0;padding:24px}}main{{max-width:1000px;margin:auto;background:white;padding:24px;border-radius:18px;box-shadow:0 8px 32px #172b4315}}input,button{{font:inherit;padding:12px;border:1px solid #b8c7db;border-radius:8px;max-width:100%}}button{{background:#3156ca;color:white;cursor:pointer}}label{{display:grid;gap:6px;margin:12px 0}}a{{color:#3156ca}}article{{border-top:1px solid #ddd;padding:15px 0;overflow-wrap:anywhere}}form.inline{{display:flex;gap:8px;flex-wrap:wrap;align-items:center}}small{{color:#64748b}}</style><main><h1>◈ Sales BI · {title}</h1>{body}</main></html>''')
logout='<form method=post action=/logout><button>Keluar</button></form>'
@app.get('/health')
def health(): return {'ok':True}
@app.get('/')
def home(r:Request):
 try: u=user(r)
 except HTTPException: return RedirectResponse('/login',303)
 if u['admin']: return RedirectResponse('/admin',303)
 try: user(r,active=True)
 except HTTPException: return page('Menunggu aktivasi','<p>Akun belum aktif atau masa berlaku berakhir. Hubungi admin setelah pembayaran. Tidak ada free trial.</p>'+logout)
 return HTMLResponse(Path(__file__).with_name('dashboard.html').read_text())
@app.get('/login')
def login_page(): return page('Login','<form method=post><label>Email<input type=email name=email required></label><label>Password<input type=password name=p required></label><button>Masuk</button></form><p><a href=/register>Daftar akun</a></p>')
@app.post('/login')
def login(email:str=Form(),p:str=Form()):
 with db() as c:
  u=c.execute('SELECT * FROM users WHERE email=%s',(email.strip().lower(),)).fetchone()
  if not u or not verify(p,u['password']): return page('Login gagal','<p>Email atau password salah.</p><a href=/login>Coba lagi</a>')
  t=secrets.token_urlsafe(32); c.execute("DELETE FROM sessions WHERE expires<=now()"); c.execute("INSERT INTO sessions VALUES(%s,%s,now()+interval '12 hours')",(token(t),u['id']))
 response=RedirectResponse('/',303); response.set_cookie('session',t,httponly=True,secure=os.environ.get('COOKIE_SECURE','true')=='true',samesite='strict',max_age=43200); return response
@app.get('/register')
def register_page(): return page('Registrasi','<p>Aktivasi hanya setelah pembayaran diverifikasi admin.</p><form method=post><label>Perusahaan<input name=company required maxlength=150></label><label>Email<input type=email name=email required maxlength=254></label><label>Password (minimal 12 karakter)<input type=password name=p minlength=12 required></label><button>Daftar</button></form><a href=/login>Login</a>')
@app.post('/register')
def register(company:str=Form(),email:str=Form(),p:str=Form()):
 if not 12<=len(p)<=256 or not 1<=len(company.strip())<=150 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254: raise HTTPException(400,'Data tidak valid')
 with db() as c: c.execute('INSERT INTO users(email,password,company) VALUES(%s,%s,%s) ON CONFLICT(email) DO NOTHING',(email.lower().strip(),password(p),company.strip()))
 return page('Registrasi','<p>Jika email belum terdaftar, akun telah dibuat. Silakan login dan hubungi admin untuk aktivasi.</p><a href=/login>Login</a>')
@app.post('/logout')
def signout(r:Request):
 with db() as c: c.execute('DELETE FROM sessions WHERE token=%s',(token(r.cookies.get('session','')),))
 res=RedirectResponse('/login',303); res.delete_cookie('session'); return res
@app.get('/admin')
def admin_page(r:Request):
 user(r,admin=True)
 with db() as c: users=c.execute('SELECT * FROM users WHERE NOT admin ORDER BY created DESC').fetchall()
 body=logout+'<p>Verifikasi pembayaran di luar aplikasi sebelum aktivasi. Tanggal kosong berarti tanpa batas.</p>'
 for u in users:
  status='Aktif' if u['active'] and (not u['expires'] or u['expires']>=datetime.now(timezone.utc).date()) else 'Tidak aktif'
  body+=f'<article><b>{escape(u["company"])}</b> · {escape(u["email"])} · {status}<form class=inline method=post action=/admin/{u["id"]}><label>Berlaku sampai<input type=date name=expires value="{u["expires"] or ""}"></label><button name=action value=activate>Aktifkan / Perpanjang</button><button name=action value=disable>Nonaktifkan</button></form></article>'
 return page('Admin',body)
@app.post('/admin/{uid}')
def admin_update(uid:int,r:Request,action:str=Form(),expires:str=Form('')):
 a=user(r,admin=True)
 if action not in ('activate','disable'): raise HTTPException(400)
 try: expiry=date.fromisoformat(expires) if expires else None
 except ValueError: raise HTTPException(400,'Tanggal tidak valid')
 with db() as c:
  result=c.execute('UPDATE users SET active=%s,expires=%s WHERE id=%s AND NOT admin',(action=='activate',expiry,uid))
  if not result.rowcount: raise HTTPException(404)
  c.execute('INSERT INTO audit(admin_id,user_id,action) VALUES(%s,%s,%s)',(a['id'],uid,action+' '+str(expiry)))
 return RedirectResponse('/admin',303)
@app.get('/api/data')
def data(r:Request):
 u=user(r,active=True)
 with db() as c: d=c.execute('SELECT company,filename,rows FROM datasets WHERE user_id=%s',(u['id'],)).fetchone()
 return d or {'company':u['company'],'filename':'Belum ada report','rows':[]}
@app.post('/api/import')
async def import_data(r:Request,file:UploadFile):
 u=user(r,active=True); raw=await file.read(10*1024*1024+1)
 if len(raw)>10*1024*1024: raise HTTPException(413,'Maksimum 10 MB')
 try: company,rows=parse(raw)
 except Exception: raise HTTPException(400,'Format report Accurate tidak dikenali atau data tidak valid. Pastikan kolom dan nominal sesuai; HPP harus total per baris.')
 with db() as c: c.execute('INSERT INTO datasets(user_id,company,filename,rows) VALUES(%s,%s,%s,%s) ON CONFLICT(user_id) DO UPDATE SET company=excluded.company,filename=excluded.filename,rows=excluded.rows,updated=now()',(u['id'],company,(file.filename or 'report.html')[:255],Jsonb(rows)))
 return {'company':company,'filename':file.filename,'rows':rows}
@app.get('/api/analytics')
def analytics_endpoint(r:Request,start:date|None=None,end:date|None=None,min_days:int=90,group:str='customer'):
 d=data(r)
 try: return analyze(d['rows'],start,end,min_days,group)
 except ValueError as e: raise HTTPException(400,str(e))

@app.get('/api/excel')
def excel(r:Request,start:date|None=None,end:date|None=None,min_days:int=90,group:str='customer'):
 d=data(r)
 try: b=workbook_bytes(d,start,end,min_days,group)
 except ValueError as e: raise HTTPException(400,str(e))
 return StreamingResponse(b,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=sales.xlsx'})
