"""Route integration tests with fixture DB; no production DB or secrets required."""
from datetime import date, timedelta
import importlib.util
import sys
import types
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

# Allow this suite to run in development environments without libpq/psycopg.
# Actual deployed application still depends on psycopg from requirements.txt.
if importlib.util.find_spec('psycopg') is None:
    fake = types.ModuleType('psycopg')
    fake.connect = lambda *a, **k: None
    rows = types.ModuleType('psycopg.rows'); rows.dict_row = object()
    t = types.ModuleType('psycopg.types')
    j = types.ModuleType('psycopg.types.json'); j.Jsonb = lambda x: x
    sys.modules.update({'psycopg': fake, 'psycopg.rows': rows, 'psycopg.types':t, 'psycopg.types.json':j})
import main
from ui import admin_html

DOMAIN = 'https://pbi.aol-acis.id'
PASSWORD = 'test-password-long-123'
class Result:
    def __init__(self, rows=(), rowcount=0): self.rows=list(rows);self.rowcount=rowcount
    def fetchone(self): return self.rows[0] if self.rows else None
    def fetchall(self): return self.rows

class FixtureDB:
    def __init__(self):
        pw=main.password(PASSWORD)
        self.users=[
            dict(id=1,email='admin@example.test',company='Admin',password=pw,admin=True,active=True,expires=None),
            dict(id=2,email='active@example.test',company='Pelanggan Aktif',password=pw,admin=False,active=True,expires=None),
            dict(id=3,email='pending@example.test',company='Pelanggan Pending',password=pw,admin=False,active=False,expires=None),
            dict(id=4,email='expired@example.test',company='Pelanggan Expired',password=pw,admin=False,active=True,expires=date.today()-timedelta(days=2)),
        ]
        self.sessions={}
        self.datasets={1:dict(company='Data Admin',filename='admin.html',rows=[]),
                       2:dict(company='Data Pelanggan',filename='customer.html',rows=[])}
    def __enter__(self): return self
    def __exit__(self,*a): return False
    def execute(self,sql,args=()):
        if 'JOIN sessions' in sql:
            uid=self.sessions.get(args[0])
            return Result(u for u in self.users if u['id']==uid)
        if 'WHERE email=%s' in sql:
            return Result(u for u in self.users if u['email']==args[0])
        if 'DELETE FROM sessions WHERE expires' in sql:return Result()
        if 'INSERT INTO sessions' in sql:
            self.sessions[args[0]]=args[1];return Result(rowcount=1)
        if 'DELETE FROM sessions WHERE token' in sql:
            self.sessions.pop(args[0],None); return Result(rowcount=1)
        if 'FROM users WHERE NOT admin' in sql:
            return Result(u for u in self.users if not u['admin'])
        if 'FROM datasets WHERE user_id' in sql:
            d=self.datasets.get(args[0]);return Result([d] if d else [])
        if 'UPDATE users SET active' in sql:
            users=[u for u in self.users if u['id']==args[2] and not u['admin']]
            for u in users:u.update(active=args[0],expires=args[1])
            return Result(rowcount=len(users))
        if 'INSERT INTO audit' in sql:return Result(rowcount=1)
        if 'INSERT INTO datasets' in sql:
            self.datasets[args[0]]=dict(company=args[1],filename=args[2],rows=args[3]);return Result(rowcount=1)
        raise AssertionError('Unexpected SQL: '+sql)

class TestNavigation(unittest.TestCase):
    def setUp(self):
        self.db=FixtureDB()
        self.patch=patch.object(main,'db',return_value=self.db);self.patch.start();self.addCleanup(self.patch.stop)
        env=patch.dict('os.environ',{'PUBLIC_URL':DOMAIN,'CUSTOM_DOMAIN':DOMAIN,'COOKIE_SECURE':'true'});env.start();self.addCleanup(env.stop)
        self.client=TestClient(main.app,base_url=DOMAIN)
    def login(self,who):
        return self.client.post('/login',headers={'Origin':DOMAIN,'Sec-Fetch-Site':'same-origin'},data={'email':who+'@example.test','p':PASSWORD})
    def test_admin_login_reaches_dashboard_and_menu(self):
        response=self.login('admin')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.url.path,'/dashboard')
        self.assertIn('Sales Performance',response.text)
        self.assertIn('Admin Pelanggan',response.text)
        self.assertIn('Top 10 Customer Lama Tidak Belanja',response.text)
        self.assertIn('Top 10 Laba Kotor Terkecil',response.text)
        a=self.client.get('/admin');self.assertIn('Manajemen Pelanggan',a.text)
        self.assertIn('Buka Sales Dashboard',a.text)
        self.assertIn('Pelanggan Pending',a.text)
        self.assertNotIn('admin@example.test',a.text)
    def test_admin_empty_list_not_failed_login(self):
        self.db.users=self.db.users[:1]
        self.login('admin')
        a=self.client.get('/admin')
        self.assertEqual(a.status_code,200)
        self.assertIn('Belum ada akun pelanggan',a.text)
        self.assertIn('href="/dashboard"',a.text)
        self.assertEqual(self.client.get('/dashboard').status_code,200)
    def test_admin_uses_own_dataset(self):
        self.login('admin')
        self.assertEqual(self.client.get('/api/data').json()['company'],'Data Admin')
        self.assertEqual(self.client.get('/api/analytics').status_code,200)
        self.assertEqual(self.client.get('/api/excel').status_code,200)
    def test_active_customer_no_admin_privilege(self):
        page=self.login('active')
        self.assertEqual(page.url.path,'/dashboard')
        self.assertNotIn('Admin Pelanggan',page.text)
        self.assertEqual(self.client.get('/admin').status_code,403)
        self.assertEqual(self.client.post('/admin/3',data={'action':'activate'},headers={'Origin':DOMAIN}).status_code,403)
        self.assertEqual(self.client.get('/api/data').json()['company'],'Data Pelanggan')
    def test_pending_and_expired_remain_blocked(self):
        for role in ('pending','expired'):
            with self.subTest(role=role):
                page=self.login(role)
                self.assertIn('Menunggu aktivasi',page.text)
                self.assertIn('Menunggu aktivasi',self.client.get('/dashboard').text)
                self.assertEqual(self.client.get('/api/data').status_code,403)
                self.assertEqual(self.client.get('/api/analytics').status_code,403)
                self.assertEqual(self.client.get('/api/excel').status_code,403)
    def test_unauthenticated_redirect(self):
        for path in ('/','/dashboard','/admin'):
            self.assertEqual(self.client.get(path,follow_redirects=False).headers['location'],'/login')
    def test_activation_and_filter(self):
        self.login('admin')
        r=self.client.get('/admin',params={'q':'pending','status':'inactive'})
        self.assertIn('Pelanggan Pending',r.text)
        self.assertNotIn('Pelanggan Aktif',r.text)
        self.assertEqual(self.client.post('/admin/3',data={'action':'activate','expires':''},headers={'Origin':DOMAIN}).status_code,200)
        self.assertEqual(self.login('pending').url.path,'/dashboard')
    def test_admin_import_file_isolated(self):
        self.login('admin')
        with patch.object(main,'parse',return_value=('Admin New',[])):
            r=self.client.post('/api/import',files={'file':('report.html',b'<html></html>','text/html')},headers={'Origin':DOMAIN})
            self.assertEqual(r.status_code,200)
        self.assertEqual(self.client.get('/api/data').json()['company'],'Admin New')
        self.assertEqual(self.db.datasets[2]['company'],'Data Pelanggan')
    def test_user_data_escaped(self):
        html=admin_html([dict(id=2,email='a@example.test',company='<script>alert(1)</script>',active=False,expires=None)],date.today(),q='<!-- LIST -->')
        self.assertNotIn('<script>alert(1)</script>',html)
        self.assertIn('&lt;!-- LIST --&gt;',html)

if __name__=='__main__': unittest.main()
