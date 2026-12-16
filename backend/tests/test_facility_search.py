import asyncio
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from app.facility_search import distance_km
from app.main import create_app
from app.profile_vault import ProfileVault


class FacilitySearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.derive = patch('app.profile_vault.derive', side_effect=lambda p, s: hashlib.sha256(p.encode()+s).digest())
        self.derive.start()
        self.app = create_app(vault=ProfileVault(Path(self.temp.name)/'care.db'))
        self.owner = self.account('owner')
        self.other = self.account('other')
        r = self.request('POST', '/local/profiles', self.owner, {
            'label': 'synthetic_profile', 'age_band': 'adult', 'synthetic_only': True,
            'consent': True, 'consent_version': 'synthetic-profile-v1'})
        self.assertEqual(r.status_code, 201)
        self.path = '/local/profiles/' + r.json()['id'] + '/facility-search'
        self.query = {'latitude': 31.5204, 'longitude': 74.3587, 'radius_km': 10,
                      'consent': True, 'synthetic_only': True}

    def tearDown(self):
        self.derive.stop()
        self.temp.cleanup()

    def request(self, method, path, auth=None, body=None):
        async def run():
            transport = httpx.ASGITransport(app=self.app, client=('127.0.0.1', 5000))
            async with httpx.AsyncClient(transport=transport, base_url='http://127.0.0.1') as client:
                return await client.request(method, path, headers=auth, json=body)
        return asyncio.run(run())

    def account(self, name):
        data = {'handle': 'synthetic_'+name, 'password': 'synthetic passphrase '+name}
        self.assertEqual(self.request('POST', '/local/accounts', body=data).status_code, 201)
        token = self.request('POST', '/local/sessions', body=data).json()['token']
        return {'Authorization': 'Bearer '+token}

    def test_distance_and_filter(self):
        self.assertAlmostEqual(distance_km(0, 0, 0, 1), 111.195, places=2)
        self.assertAlmostEqual(distance_km(0, 179.9, 0, -179.9), 22.239, places=2)
        r = self.request('POST', self.path, self.owner, self.query)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers['cache-control'], 'no-store')
        items = r.json()['facilities']
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0]['distance_km'], 0)
        r = self.request('POST', self.path, self.owner, {**self.query, 'kind': 'hospital'})
        self.assertEqual([x['kind'] for x in r.json()['facilities']], ['hospital'])
        r = self.request('POST', self.path, self.owner, {**self.query, 'radius_km': 0.01, 'kind': 'hospital'})
        self.assertEqual(r.json()['facilities'], [])

    def test_authorization_and_validation(self):
        self.assertEqual(self.request('POST', self.path, body=self.query).status_code, 401)
        self.assertEqual(self.request('POST', self.path, self.other, self.query).status_code, 404)
        for change in ({'latitude': 91}, {'longitude': -181}, {'radius_km': 101},
                       {'consent': False}, {'synthetic_only': False}, {'kind': 'unknown'}, {'extra': 1}):
            self.assertEqual(self.request('POST', self.path, self.owner, {**self.query, **change}).status_code, 422)
