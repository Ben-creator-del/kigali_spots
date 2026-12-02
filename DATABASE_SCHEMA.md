# KigaliSpots Database Schema

Last updated: 2026-11-26

## Current schema

| Model | Purpose | Key relationships |
|---|---|---|
| `accounts.User` | Authentication and ownership | UUID primary key, role, profile fields |
| `businesses.Business` | Brand/operator | Owner FK to User |
| `places.Zone` | Neighbourhood reference data | Referenced by Place |
| `places.Place` | Physical venue/branch | Business FK, Zone FK |
| `places.PlacePhoto` | Place image metadata | Place FK |
| `places.PlaceAmenity` | Place/amenity relationship | Place FK, Amenity FK |
| `places.Amenity` | Facility/reference data | Used by PlaceAmenity |
| `intents.Intent` | User purpose/reference data | Used by PlaceIntent |
| `intents.PlaceIntent` | Place/intent relationship | Place FK, Intent FK |

## Required launch schema

### Categories

- `places.Category`: UUID, name, slug, description, icon, sort order, active state, optional parent
- `places.PlaceCategory`: Place FK, Category FK, primary flag, timestamps

### Opening hours

- `places.OpeningHour`: Place FK, weekday, opening time, closing time, closed flag

### Operational signals

- `places.SignalType`: name/key, label, description, allowed values, expiry duration, active state
- `places.PlaceSignal`: Place FK, SignalType FK, value, note, source, source user, observation/expiration timestamps, confidence, moderation state

### Business updates

- `businesses.BusinessUpdate`: Business FK, optional Place FK, update type, message, creator, start/expiry timestamps, status

### Corrections

- `places.UserCorrection`: Place FK, nullable/optional submitter, field name, suggested value, explanation, evidence, status, reviewer, timestamps

### Lifecycle states

- Business status: Draft, Pending, Approved, Rejected, Suspended
- Place listing status: Draft, Pending review, Published, Rejected, Suspended, Archived
- Place verification status: Unverified, Pending verification, Verified, Rejected

## Current constraints and risks

- Coordinates are validated in application code but need database `CHECK` constraints.
- Existing duplicate WiFi records require a data migration.
- Slug, FK, and verified fields contain redundant indexes in migration/model history.
- Place photos currently permit a null place and need required-place/moderation semantics.
- PostGIS is not implemented in the local SQLite environment.

## Implemented launch tables

- `places.Category`
- `places.PlaceCategory`
- `places.OpeningHour`
- `places.SignalType`
- `places.PlaceSignal`
- `places.UserCorrection`
- `businesses.BusinessUpdate`

The models now include listing and verification status fields on `Place`, lifecycle status on `Business`, and moderation metadata on `PlacePhoto`.
