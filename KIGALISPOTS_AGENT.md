# KigaliSpots Engineering Agent Status

Last updated: 2026-11-30

## Project state

- Django modular monolith
- Django Templates
- Local development database: SQLite
- Production database target: PostgreSQL/PostGIS
- Authentication: custom UUID-based user model
- Static rendering: local CSS/JS plus Django Templates
- Current public route set and existing owner workflows remain in place
- Launch MVP backend features are implemented against the applied schema; no migrations were created.
- The user-provided `KIGALISPOTS_DATABASE_BLUEPRINT.md` is the target database specification. Its additional capabilities are not presumed implemented; architecture approval and data-protection review are required before schema changes.
- Discovery UX fixes are implemented and browser-verified: relationship-backed amenity filtering, mouse/keyboard horizontal carousel movement without page scrolling or visible arrows, and breadcrumb removal.

## Initial baseline (before launch feature implementation)

Verified:

- Django system checks pass.
- All existing migrations are applied.
- The local database is `kigalispots/db.sqlite3`.
- `python manage.py test` initially discovered 0 tests before these feature tests were added.
- Core database counts: 6 users, 13 businesses, 6 zones, 12 places, 11 amenities, 32 place intents, 44 place amenities.
- No `git` executable is available in the current PowerShell environment, so Git status and branch operations could not be inspected.

Database backup:

- `C:\Users\BenjaminIRANZI\.copilot\session-state\711b6d05-1ce9-49d7-91ff-468aec5f9328\files\kigalispots-db-20261126-182439685.sqlite3`
- Original and backup pass SQLite `PRAGMA integrity_check`.
- Table counts match between original and backup.

## Existing schema

- `accounts.User`
- `businesses.Business`
- `businesses.BusinessUpdate`
- `places.Zone`
- `places.Amenity`
- `places.Place`
- `places.PlacePhoto`
- `places.PlaceAmenity`
- `places.Category` / `places.PlaceCategory`
- `places.OpeningHour`
- `places.SignalType` / `places.PlaceSignal`
- `places.UserCorrection`
- `intents.Intent`
- `intents.PlaceIntent`

## Implemented launch backend features

- Place discovery supports category, intent, zone, and all-selected amenity filters, including category text search and category links from browse pages.
- Owners can manage opening-hour intervals, submit moderated place signals with signal-type expiry, and create/edit/cancel business updates from the dashboard.
- Public visitors can submit corrections for published places; admin actions accept/reject corrections and approve/reject signals.
- Place signal querysets expose only the latest approved, not-yet-expired signal for each place/type; public place detail context includes current signals, hours, and active updates.
- Ownership is enforced in owner view querysets and related form choices; corrections do not directly update place records.
- Admin now exposes categories, place categories, opening hours, signals, corrections, and business updates, with moderation actions.
- Reference-data seeding resolves amenity names case-insensitively to respect the existing case-fold uniqueness constraint.
- Added owner routes `/places/<slug>/hours/`, `/places/<slug>/signals/submit/`, `/business-updates/create/`, `/business-updates/<uuid:pk>/edit/`, and POST `/business-updates/<uuid:pk>/cancel/`; public corrections use `/places/<slug>/corrections/create/`.

## Migration safety

- All additive database migrations were tested on a copied SQLite database before active execution.
- The active database remains protected by the verified pre-blueprint backup.
- `makemigrations --check --dry-run` reports no model changes.
- PostgreSQL/PostGIS is configured but not locally executable until PostgreSQL, PostGIS, psycopg and GDAL are available.

## Next phase
Database schema migration Phase 2 and the launch MVP backend implementation are complete. No frontend redesign was undertaken.
Independent security review findings were fixed and documented in `SECURITY_REVIEW.md`.

The user has now supplied a broader database completion mission and `KIGALISPOTS_DATABASE_BLUEPRINT.md`. That blueprint is a target, not a record of current functionality. Any new schema work remains gated on a read-only architecture approval and a verified migration/backup plan. Current blueprint review status: in progress.

## Validation

- `python manage.py test`: 38 tests pass.
- `python manage.py check`: passes.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- `python scripts/validate_templates.py`: passes.
