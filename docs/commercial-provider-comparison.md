# Maritime data provider comparison

This is an implementation-planning comparison, not an endorsement, procurement recommendation, or legal review. It records public product capabilities and integration entry points that were available during Phase 5 research. Vendor pricing, coverage guarantees, service levels, and contract terms were not publicly verified; request current written proposals and review each licence before use.

## Current PortSafe boundary

PortSafe's vessel positions, vessel attributes used by the demo, and port-activity statistics remain fictional. The map and vessel WebSocket do not use AIS. Optional Official Data mode is limited to environmental information from ECCC and DFO IWLS. There are no commercial credentials, subscriptions, provider SDKs, or commercial vessel data integrations in this phase.

## Options reviewed

| Provider/product | Publicly described capabilities | Integration and access notes | Potential fit / cautions |
| --- | --- | --- | --- |
| [Kpler Ship Tracking](https://www.kpler.com/solutions/fundamental-intelligence/ship-tracking) and [Maritime Data Services](https://www.kpler.com/product/maritime/data-services) | Kpler describes AIS ship tracking, real-time and historical vessel events, predictive events, and ship data. Its maritime data page describes access through APIs and a live NMEA stream. | The pages direct prospective customers to request a demo/contact sales. [Kpler's developer portal](https://developers.kpler.com/) is public, but commercial access and entitlements require confirmation with the vendor. The former MarineTraffic AIS API URL redirects to Kpler Maritime Data Services. No public price or PortSafe-specific licence terms were established. | Candidate for authorized vessel positions, event history, port-call data, and future API integration. Confirm Canadian coverage, refresh intervals, historical depth, vessel identity quality, redistribution/display rights, quotas, outage support, and exact API/stream products in a contract. |
| [Pole Star Maritime Intelligence Platform](https://www.polestarglobal.com/pole-star-platform/) | Pole Star describes a platform combining vessel, port, ownership, and risk data, with API and alert access, plus operational and predictive analytics. | The public page offers a sales contact form. Public evidence reviewed here did not establish self-serve API access, pricing, specific Canadian port-call coverage, or the contractual data rights relevant to PortSafe. | Potential fit where vessel visibility must be combined with ownership, risk, and compliance data. Verify data provenance, API scopes, Canadian coverage, historical retention, rights to display/store/export data, and onboarding/SLA before considering an adapter. |
| [AISHub](https://www.aishub.net/) | Community AIS network with a JSON area-bounded API, published as free to qualifying contributing members. API access is at most once per minute. Public terms allow approved member use, own products, research, statistics, and port-call/trade-flow work, and require visible contributor attribution. | Access is conditional: share at least one own AIS station feed with sufficient vessel coverage and uptime, meet quality thresholds, obtain a member API key, and keep that key private. The raw-AIS terms prohibit redistributing raw positions or historical tracks. | Selected as a conditional aggregate-only adapter. PortSafe must not return or persist individual MMSI names or positions. Only counts and navigation categories are retained. Coverage is network-dependent and must not be represented as complete or suitable for navigation. |
| [Navlo](https://navlo.com/) | No maritime offering could be verified. The domain currently redirects to a domain-for-sale listing. | No public product, developer documentation, API, pricing, terms, or coverage statements are available. | Rejected. Do not enter a key or API URL until an actual, identifiable service and licensed terms are available. |
| [AISStream](https://aisstream.io/) | Free geographic WebSocket AIS stream; direct browser connections are disallowed and credentials must remain backend-side. | New key creation is currently disabled, and the provider documents a shutdown on December 31, 2026. It exposes precise individual positions and is therefore inconsistent with this phase's aggregate-only/privacy boundary. | Rejected for Phase 5.1. |

These pages describe vendor products, not independent performance measurements. Product names and capabilities may change. The comparison intentionally does not infer a rate card, assert a guaranteed API contract, or rank the providers.

## Government environmental sources used by PortSafe

These are not vessel-tracking providers and do not supply commercial traffic/port-call metrics:

- [ECCC City Page Weather collection](https://api.weather.gc.ca/collections/citypageweather-realtime) is labelled experimental in its API catalogue and provides current conditions and forecasts for a selection of Canadian cities. Its [Marine Forecasts and Warnings collection](https://api.weather.gc.ca/collections/marineweather-realtime) provides forecast products. Use remains subject to source terms and the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada), including source attribution and non-endorsement conditions.
- [DFO Integrated Water Level System API](https://api-iwls.dfo-mpo.gc.ca/v3/api-docs/v1) provides station metadata and time-series observations/predictions. The API specification links its [API licence](https://www.tides.gc.ca/en/licence-agreement) and [terms of service](https://www.dfo-mpo.gc.ca/terms-avis/terms-conditions-avis-eng.htm). Review those terms for the intended storage, display, and redistribution use.

PortSafe keeps provider attribution, source timestamps, and freshness/provider status in its responses. ECCC and DFO environment data is kept separate from the simulated vessel data and is never represented as ship traffic.

## Selection checklist for a future authorized provider

Before creating an adapter, obtain written answers for:

1. Coverage for Halifax, Saint John, Vancouver, and their approaches; terrestrial/AIS satellite coverage and known gaps.
2. Position update cadence, latency definitions, outage history, event semantics, and historical retention.
3. API/stream schema, authentication method, rate/concurrency limits, sandbox access, versioning, and change/deprecation process.
4. Rights to persist raw and normalized observations, show them on a public map, derive aggregate analytics, export reports, cache during outages, and retain/delete data.
5. Data attribution requirements, audit obligations, permitted users, and geographic or vessel-class restrictions.
6. Written pricing, minimum commitment, overage charges, support response times, and service-level remedies.
7. Security review, credential rotation, privacy terms, subprocessors, and incident notification requirements.

Only after authorization and a documented contract review should a provider-specific adapter be added behind the existing provider interface. Keep mock/demo mode available and make production provider failures explicit rather than substituting fictional or unrelated live data.
