# KigaliSpots Database Migration Report

Last updated: 2026-11-30

## Safety status

- Active database: local SQLite
- Migration backup: verified
- Backup location: `C:\Users\BenjaminIRANZI\.copilot\session-state\711b6d05-1ce9-49d7-91ff-468aec5f9328\files\kigalispots-db-20261126-182439685.sqlite3`
- Pre-blueprint backup: `C:\Users\BenjaminIRANZI\.copilot\session-state\711b6d05-1ce9-49d7-91ff-468aec5f9328\files\kigalispots-db-20261130-pre-blueprint.sqlite3`
- Migration test copy: `C:\Users\BenjaminIRANZI\.copilot\session-state\711b6d05-1ce9-49d7-91ff-468aec5f9328\files\kigalispots-db-migration-test-20261130.sqlite3`
- `PRAGMA integrity_check`: both original and backup return `ok`
- Table counts: matched before migration work
- Existing migration history: no pending migrations before schema implementation

## Migration policy

No migration is applied to the active database until:

1. Database Architect schema approval is recorded.
2. Migration Specialist backup and copy-testing requirements are satisfied.
3. Migration operations are reviewed.
4. The migration is tested against an isolated copy.

## Planned migration groups

1. Reference and category models
2. Opening hours
3. Signal types and observations
4. Business lifecycle and updates
5. Place listing/verification metadata
6. Correction workflow
7. Photo moderation metadata
8. WiFi duplicate cleanup
9. Coordinate constraints and index cleanup

Record counts must be compared after each data migration.

## Applied migration groups

- `intents.0002_intent_description_intent_is_active_and_more`
- `businesses.0002_business_status_business_website_and_more`
- `places.0003_category_openinghour_placecategory_placesignal_and_more`
- `places.0004_remove_openinghour_opening_hour_consistent_times_and_more`
- `places.0005_openinghour_opening_hour_distinct_times_and_more`
- `businesses.0003_businessplan_businesssubscription_contactevent_and_more`
- `places.0006_savedplace_signalreport_and_more`
- `businesses.0004_approve_businesses_with_live_places`
- `places.0007_postgis_location_index`
- `places.0008_seed_place_categories_and_retire_romantic_amenity`
- `businesses.0005_alter_businessplan_currency_and_more`
- `places.0009_category_unique_category_name_casefold_and_more`
- `reviews.0001_initial`
- `reviews.0002_review_review_valid_moderation_status_and_more`

Record preservation and integrity checks pass after these migrations.

## Database mission result

- Pricing fields, price filtering and price provenance fields are implemented.
- Visitor reviews, review reports, moderated rating aggregates and rating filters are implemented.
- `BusinessMember`, `SignalReport` and `SavedPlace` are implemented.
- `BusinessPlan`, `BusinessSubscription`, `FeaturedPlacement` and `ContactEvent` are implemented.
- Existing 11 published-place businesses were reconciled from `PENDING` to `APPROVED`.
- Four categories were seeded and 11 existing place-category links were reconstructed.
- The subjective `Romantic` amenity was deactivated after matching four existing relations to the `Date` intent.
- SQLite copy migration and live SQLite migration completed successfully.
- PostgreSQL/PostGIS remains blocked locally by unavailable PostgreSQL/PostGIS service and Python GDAL/driver dependencies.

## Verification

- Full app suite: 43 tests pass.
- Django system check: pass.
- Migration drift check: no changes detected.
- Active SQLite integrity check: `ok`.
- Active SQLite foreign-key violations: 0.
