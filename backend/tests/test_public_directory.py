import asyncio
import unittest
import httpx
from app.main import create_app
from app.public_directory import RECORDS, SOURCE


class PublicDirectoryTests(unittest.TestCase):
    def request(self, body, peer='127.0.0.1'):
        async def run():
            transport = httpx.ASGITransport(app=create_app(), client=(peer, 5000))
            # Directory contains public facts, but is registered only with local profiles enabled.
            from tempfile import TemporaryDirectory
            from pathlib import Path
            from app.profile_vault import ProfileVault
            with TemporaryDirectory() as temp:
                transport = httpx.ASGITransport(app=create_app(vault=ProfileVault(Path(temp)/'care.db')), client=(peer, 5000))
                async with httpx.AsyncClient(transport=transport, base_url='http://127.0.0.1') as client:
                    return await client.post('/local/public-facilities', json=body)
        return asyncio.run(run())

    def test_public_results_and_provenance(self):
        for city in ('Lahore', 'Rawalpindi', 'Faisalabad', 'Multan'):
            response = self.request({'city': city, 'location_consent': True})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['cache-control'], 'no-store')
            items = response.json()['facilities']
            self.assertTrue(items)
            self.assertTrue(all(x['city'] == city and x['source_url'] == SOURCE for x in items))
            self.assertTrue(all('unverified' in x['status'] for x in items))
        self.assertEqual(len(RECORDS), len(set(RECORDS)))

    def test_consent_and_local_boundary(self):
        self.assertEqual(self.request({'city': 'Lahore', 'location_consent': False}).status_code, 422)
        self.assertEqual(self.request({'city': 'Unknown', 'location_consent': True}).status_code, 422)
        self.assertEqual(self.request({'city': 'Lahore', 'location_consent': True, 'latitude': 1}).status_code, 422)
        self.assertEqual(self.request({'city': 'Lahore', 'location_consent': True}, '192.0.2.1').status_code, 403)
