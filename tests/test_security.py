import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from security import normalize_origin, allowed_origins, security_middleware

DOMAIN='https://pbi.aol-acis.id'

class TestSecurity(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict('os.environ', {'PUBLIC_URL':'https://sales-demo.up.railway.app/', 'CUSTOM_DOMAIN':DOMAIN,'ALLOWED_ORIGINS':''},clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        app=FastAPI()
        app.middleware('http')(security_middleware)
        @app.get('/login')
        def get(): return {'ok':True}
        @app.post('/login')
        def login(): return {'ok':True}
        @app.post('/api/import')
        def upload(): return {'ok':True}
        @app.post('/admin/42')
        def admin(): return {'ok':True}
        self.client=TestClient(app,base_url=DOMAIN)

    def test_custom_domain_login(self):
        r=self.client.post('/login',headers={'Origin':DOMAIN,'Sec-Fetch-Site':'same-origin'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['referrer-policy'],'same-origin')
        self.assertEqual(r.headers['cache-control'],'no-store')

    def test_get_login_policy(self):
        r=self.client.get('/login')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['referrer-policy'],'same-origin')

    def test_railway_config_and_custom(self):
        for domain in (DOMAIN,'https://sales-demo.up.railway.app'):
            self.assertEqual(self.client.post('/login',headers={'Origin':domain}).status_code,200)

    def test_referer_fallback(self):
        self.assertEqual(self.client.post('/login',headers={'Referer':DOMAIN+'/login'}).status_code,200)
        self.assertEqual(self.client.post('/login',headers={'Referer':'https://attacker.example/login'}).status_code,403)

    def test_reject_missing_null_and_foreign(self):
        cases=[{}, {'Origin':'null'}, {'Origin':'https://attacker.example'}, {'Origin':DOMAIN+'.attacker.example'},
               {'Origin':'null','Referer':DOMAIN+'/login'}, {'Origin':'https://evil.example','Referer':DOMAIN+'/login'},
               {'X-Forwarded-Host':'pbi.aol-acis.id'}]
        for headers in cases:
            with self.subTest(headers=headers): self.assertEqual(self.client.post('/login',headers=headers).status_code,403)

    def test_cross_site_and_same_site(self):
        for fetch in ('cross-site','same-site'):
            self.assertEqual(self.client.post('/login',headers={'Origin':DOMAIN,'Sec-Fetch-Site':fetch}).status_code,403)

    def test_other_write_endpoints_still_protected(self):
        for path in ('/api/import','/admin/42'):
            self.assertEqual(self.client.post(path,headers={'Origin':DOMAIN}).status_code,200)
            self.assertEqual(self.client.post(path,headers={'Origin':'https://attacker.example'}).status_code,403)

    def test_config_normalization(self):
        with patch.dict('os.environ',{'PUBLIC_URL':'pbi.aol-acis.id/login','CUSTOM_DOMAIN':'','ALLOWED_ORIGINS':'https://other.example:443/, http://localhost:8000, *'}):
            self.assertEqual(allowed_origins(),{DOMAIN,'https://other.example','http://localhost:8000'})
        self.assertIsNone(normalize_origin('https://user@pbi.aol-acis.id'))
        self.assertIsNone(normalize_origin('http://pbi.aol-acis.id'))
        self.assertEqual(normalize_origin('https://pbi.aol-acis.id:443'),DOMAIN)
    
    def test_default_domain_if_old_public_url(self):
        import os
        with patch.dict('os.environ',{'PUBLIC_URL':'https://old.up.railway.app','ALLOWED_ORIGINS':''}):
            os.environ.pop('CUSTOM_DOMAIN',None)
            self.assertIn(DOMAIN,allowed_origins())
            self.assertEqual(self.client.post('/login',headers={'Origin':DOMAIN}).status_code,200)

if __name__=='__main__': unittest.main()
