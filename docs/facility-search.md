# Local facility search

Health Map can search three fictional facilities using manually entered synthetic coordinates. Results are ranked by great-circle distance and filtered by radius and optional facility kind in the API. Distances are approximate, not travel times. The request requires a local authenticated profile and explicit consent. Coordinates are processed in memory, never saved by this feature. The mobile screen does not request GPS permission or contact external services.

The directory contains no real facilities and cannot establish availability or book appointments. Before using real directory data, verify its license, freshness, attribution, coverage and operational safety. [OpenStreetMap licensing](https://www.openstreetmap.org/copyright) requires attribution and may impose database share-alike obligations. [FHIR Location](https://hl7.org/fhir/location.html) describes location coordinates and search conventions. No data from either service is imported.

Focused tests cover distance calculations across the date line, filtering, authorization, validation and cache prevention. Mobile analysis is available locally. Flutter execution and physical-device testing require an approved build host.
