"""Offline synthetic facility discovery. Coordinates are transient and never stored."""
from math import asin, cos, radians, sin, sqrt
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StrictBool, field_validator

from .profile_api import StrictModel, local_only
from .profile_vault import InvalidLogin, Missing

Kind = Literal['clinic', 'hospital', 'pharmacy']

# Fictional fixtures only. No assertion of real-world availability.
FACILITIES = (
    ('synthetic_clinic', 'clinic', 31.5204, 74.3587),
    ('synthetic_hospital', 'hospital', 31.5300, 74.3700),
    ('synthetic_pharmacy', 'pharmacy', 31.5150, 74.3500),
)


def distance_km(lat1, lon1, lat2, lon2):
    a, b = radians(lat1), radians(lat2)
    h = sin((b-a)/2)**2 + cos(a)*cos(b)*sin(radians(lon2-lon1)/2)**2
    return 6371.0088 * 2 * asin(sqrt(max(0, min(1, h))))


class FacilityQuery(StrictModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    radius_km: float = Field(default=10, gt=0, le=100, allow_inf_nan=False)
    kind: Kind | None = None
    consent: StrictBool
    synthetic_only: StrictBool

    @field_validator('consent', 'synthetic_only')
    @classmethod
    def required(cls, value):
        if not value:
            raise ValueError('Explicit consent and synthetic data required')
        return value


def facility_router(vault):
    router = APIRouter(prefix='/local/profiles/{profile}', dependencies=[Depends(local_only)])
    bearer = HTTPBearer(auto_error=False)

    @router.post('/facility-search')
    def search(profile: str, query: FacilityQuery,
               credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != 'bearer' or len(credentials.credentials) > 128:
            raise HTTPException(401, 'Session required')
        try:
            profiles = vault.list_profiles(credentials.credentials)
            if not any(item['id'] == profile for item in profiles):
                raise Missing()
        except InvalidLogin:
            raise HTTPException(401, 'Invalid session') from None
        except Missing:
            raise HTTPException(404, 'Resource not found') from None
        results = []
        for label, kind, lat, lon in FACILITIES:
            distance = distance_km(query.latitude, query.longitude, lat, lon)
            if distance <= query.radius_km and (query.kind is None or query.kind == kind):
                results.append({'label': label, 'kind': kind, 'latitude': lat,
                                'longitude': lon, 'distance_km': round(distance, 2)})
        results.sort(key=lambda item: (item['distance_km'], item['label']))
        return {'facilities': results, 'synthetic_only': True}

    return router
