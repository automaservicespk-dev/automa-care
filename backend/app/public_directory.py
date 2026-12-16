"""Public facility facts from a government directory. No location collection."""
from fastapi import APIRouter, Depends
from typing import Literal
from pydantic import StrictBool, field_validator
from .profile_api import StrictModel, local_only

SOURCE = 'https://zakat.punjab.gov.pk/provincial-level-hospitals'
RECORDS = (
    ('Mayo Hospital', 'Lahore'),
    ('Punjab Institute of Cardiology', 'Lahore'),
    ('Children Hospital, Institute of Child Health', 'Lahore'),
    ('Benazir Bhutto Hospital', 'Rawalpindi'),
    ('Cantonment General Hospital', 'Rawalpindi'),
    ('Allied Hospital', 'Faisalabad'),
    ('Faisalabad Institute of Cardiology', 'Faisalabad'),
    ('Nishtar Hospital', 'Multan'),
    ('Children Hospital Complex', 'Multan'),
)


class DirectoryQuery(StrictModel):
    city: Literal['Lahore', 'Rawalpindi', 'Faisalabad', 'Multan']
    location_consent: StrictBool

    @field_validator('location_consent')
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError('Manual city selection consent required')
        return value


def public_directory_router():
    router = APIRouter(prefix='/local', dependencies=[Depends(local_only)])

    @router.post('/public-facilities')
    def search(query: DirectoryQuery):
        # City selection is transient. Listings do not establish current availability.
        return {'facilities': [{'label': name, 'city': city, 'source_url': SOURCE,
                                'source_checked': '2026-12-16',
                                'status': 'Listed by source; current availability unverified'}
                               for name, city in RECORDS if city == query.city]}
    return router
