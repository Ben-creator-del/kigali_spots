# KigaliSpots Feature Status

Updated: 2026-11-30

## Launch MVP backend — implemented

- **Categories and discovery:** Active categories are available on browse/search views. Search accepts `category`, `intent`, `zone`, and repeated `amenity` query parameters; multiple amenities are combined with AND. Category names are also included in text search.
- **Opening hours:** Business owners can add, edit, and remove opening-hour intervals for only their own places. Opening-hour management is linked from the dashboard and place detail owner actions.
- **Operational signals:** Owners can submit signals for their own places. Submissions are pending moderation and expire after the selected signal type's configured duration. Current-signal queries exclude pending/rejected and expired records and return the latest approved value per place and signal type.
- **Corrections:** Visitors can suggest corrections on published place pages. Submission does not directly modify place data; staff can accept or reject items in admin with reviewer and review-time tracking.
- **Business updates:** Owners can create, edit, and cancel updates for only their businesses and places. Active, in-range updates are available in public place detail context.
- **Ownership:** Owner endpoints scope place/business/update objects to the signed-in user; forms also restrict related business and place choices to owned records.
- **Admin:** Category, place-category, opening-hour, signal-type, place-signal, correction, and business-update records are registered. Admin provides signal moderation and correction review actions. Place listing and verification statuses are visible in admin.
- **Templates:** Only minimal wiring was added for search category selection, browse links, owner controls, public correction submission, and place operational information.

## Discovery UX fixes — implemented

- **Amenity filters:** Checkbox changes immediately request the results fragment and update the URL. Filters use actual `PlaceAmenity` relationships; multiple selected amenities combine with AND, deselection works, and existing search, zone, intent, category, and sort criteria are preserved. Selected state is synchronized on change.
- **Homepage carousel:** The home place track has no visible arrow controls. Mouse drag moves only the horizontal track; keyboard arrow keys are available when the carousel region is focused. Native card dragging/click navigation is suppressed during a drag, and page vertical scroll remains stable.
- **Place detail context:** Visible breadcrumbs have been removed while retaining a concise zone/category label and existing URLs.

## Database blueprint follow-up — implemented on SQLite

- Structured place pricing fields and backend price/rating discovery are implemented.
- Visitor reviews and review reports with moderation and aggregate rating discovery are implemented.
- `BusinessMember`, `SignalReport`, and `SavedPlace` are implemented with database constraints and role/privacy views.
- `BusinessPlan`, `BusinessSubscription`, `FeaturedPlacement`, and `ContactEvent` are implemented.
- Existing published-place businesses were safely reconciled to approved status.
- Geographic decimal coordinates, a portable point field, geographic fallback queries and PostGIS configuration are implemented.
- Real PostgreSQL/PostGIS execution remains blocked locally by unavailable PostgreSQL/PostGIS service and Python GDAL/driver dependencies.

## Added endpoints

- Search filters use `category`, `intent`, `zone`, and repeated `amenity` GET parameters on the existing `/search/` route.
- Owner endpoints: `/places/<slug>/hours/`, `/places/<slug>/signals/submit/`, `/business-updates/create/`, `/business-updates/<uuid:pk>/edit/`, and POST `/business-updates/<uuid:pk>/cancel/`.
- Public correction endpoint: `/places/<slug>/corrections/create/` (published places only).

## Schema and route safety

- Existing models and applied migrations were preserved; no migration is pending.
- Existing routes remain available; the feature endpoints were added alongside them.

## Verification

- Previous full Django suite: 38 tests passed; the two new amenity-filter regression tests pass.
- Django system checks: pass.
- Migration check: no changes detected.
- Template validation: pass.
- Browser verification: single and combined amenity filters, deselection, preserving zone and intent, zero-results state, active filter appearance, horizontal carousel drag with stable page scroll, no visible arrows, and breadcrumb absence all verified.
