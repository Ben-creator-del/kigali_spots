# KigaliSpots - Recent Updates

Last updated: 2026-11-30

## Current Status

- Django project is running locally at `http://127.0.0.1:8000`
- Homepage responds with HTTP 200
- Django system checks pass
- Database migrations are up to date
- Template validation passes
- Discovery filters and the homepage carousel have been verified in the browser
- Database mission implementation is applied to the live SQLite database
- PostgreSQL/PostGIS remains an infrastructure blocker locally

## Documentation Maintenance

Every future code, configuration, structure, dependency, migration, or documentation update must also update this file.

Before completing an update:

- Add a concise entry under `Recent Changes`
- Record any changed files or project structure
- Record new setup or run commands
- Update the `Last updated` date
- Verify that the documented status still matches the project

## Recent Changes

### 11. Implemented the database priorities

- Added structured place pricing and price/rating filters.
- Added moderated visitor reviews, review reports, review counts and rating aggregates.
- Added `BusinessMember`, `SignalReport`, `SavedPlace`, `BusinessPlan`, `BusinessSubscription`, `FeaturedPlacement`, and `ContactEvent`.
- Added geographic point storage, SQLite fallback distance search, PostGIS settings and migration hooks.
- Reconciled 11 existing published-place businesses to approved status; seeded four categories and place-category links.
- Deactivated the subjective `Romantic` amenity and retained the existing `Date` intent for matching places.
- Applied and verified migrations on a copy before applying them to the live SQLite database.

Verification:

- App-specific suite: 43 tests pass.
- Django checks and migration drift checks pass.
- Active SQLite integrity: `ok`.
- Active SQLite foreign-key violations: 0.
- PostgreSQL/PostGIS runtime testing is blocked until PostgreSQL/PostGIS, psycopg and GDAL are available locally.

### 9. Fixed discovery filters and homepage carousel behavior

- Amenity filters update results immediately without a full-page reload, combine against database relationships, and preserve selected zone, category, intent, search, and sort criteria.
- Added selected-filter state updates for keyboard and pointer input; added regression tests for composed filters and empty results.
- Homepage place cards can be dragged horizontally with a mouse; keyboard arrow keys also move the track. Dragging no longer navigates to a card or changes the page scroll position, and no carousel arrows are shown.
- Removed visible breadcrumb navigation from place detail pages; place context remains as a subtle zone/category label.
- No routes or database schema changed.

Changed files:

- `kigalispots/static/js/ui.js`
- `kigalispots/static/css/home.css`
- `kigalispots/templates/core/home.html`
- `kigalispots/templates/places/search.html`
- `kigalispots/templates/places/detail.html`
- `kigalispots/static/css/legacy-utilities.css`
- `kigalispots/places/tests.py`

Verification:

- Two focused amenity-filter tests pass; Django system checks and template validation pass.
- Browser verified single and combined amenities, deselection, other filters retained, empty results, selected visuals, horizontal dragging with stable page scroll, no visible arrows, and no detail-page breadcrumbs.

### 10. Recorded the incoming database target blueprint

- The user-provided `KIGALISPOTS_DATABASE_BLUEPRINT.md` and master database mission are being treated as target architecture, not proof that all listed models and capabilities exist.
- Schema implementation is pending architecture approval and an explicit data-preservation/migration plan; no new database changes were made as part of this discovery UX update.

### 8. Independent security review fixes

- Public place queries now exclude suspended/rejected businesses and inactive zones.
- Direct intent pages and navigation exclude inactive intents/zones.
- Public place detail renders approved photos only.
- Accepted corrections apply supported place/business fields transactionally and cannot be reviewed twice.
- Public category, zone, intent, and amenity totals use the complete public lifecycle state.

Verification:

- Django system checks pass.
- 38 targeted Django tests pass.
- Migration drift: none.

### 7. Reconstructed the MVP database schema

Applied the Database Architect-approved schema for:

- Category and PlaceCategory
- OpeningHour
- SignalType and PlaceSignal
- BusinessUpdate
- UserCorrection
- Business lifecycle status
- Place listing and verification statuses
- Photo moderation metadata
- Coordinate and primary-category constraints

The migration was tested against an isolated copy of the verified backup before live application. It was also applied to the live local SQLite database.

Migration results:

- Users preserved: 6
- Businesses preserved: 13
- Zones preserved: 6
- Places preserved: 12
- Place intents preserved: 32
- Place amenities preserved: 44
- Amenity records normalized from 11 to 10 by merging the duplicate WiFi records
- Three reusable signal types seeded: WiFi, Power, and Crowd
- Eleven places backfilled as published and verified
- SQLite integrity check: `ok`
- SQLite foreign-key check: no violations
- Django migration drift: none

### 6. Fixed remaining styles and static compatibility

Added `static/css/legacy-utilities.css` and loaded it after the design system.

This compatibility stylesheet restores layout utilities used by existing pages that have not yet received page-specific redesign templates, including:

- Search and category pages
- Login and registration pages
- Place detail and dashboard pages
- Business and place forms
- Spacing, flex, grid, typography, badge, card, and form utility classes

The redesign foundation now has local CSS and JavaScript only; no external Tailwind CDN or font framework is required.

Django's static configuration was corrected to point at `kigalispots/static` and the final batch was verified with:

- Django system checks
- Template validation
- HTTP checks for homepage, CSS, and JavaScript assets
- Browser checks for the homepage, search, and login pages

### 5. Added the first futuristic landing-page design batch

Added a dark, glassmorphism-inspired design foundation for KigaliSpots:

- `static/css/design-system.css`
- `static/css/home.css`
- `static/js/ui.js`
- Redesigned `templates/base.html`
- Redesigned `templates/core/home.html`
- Redesigned shared navigation, footer, place card, and intent icon components

Design decisions:

- Deep navy base with emerald and cyan accents
- Glass cards with thin borders and soft glow effects
- Mobile-first responsive layout
- Reduced-motion support
- Optional dark/light theme preference stored in the browser
- Page loader, reveal-on-scroll, 3D card tilt, and lightweight hover motion
- External Tailwind and Google Fonts dependencies removed from the redesigned foundation

No Django route, model, form field, or database behavior was changed in this batch.

### 4. Added realistic demo places

Expanded the `seed_reference_data` management command with demo businesses and places across six Kigali zones:

- Remera
- Kimironko
- Kiyovu
- Nyamirambo
- Kacyiru
- Gisozi

The seeded places cover the `Eat`, `Work`, `Date`, `Stay`, and `Meet` niches. Eleven places are verified and visible on public pages, while Pili Pili remains pending verification to demonstrate the owner/dashboard workflow.

Demo business owner credentials for local development:

```text
Email: demo.owner@kigalispots.local
Password: DemoPass123!
```

Re-run the demo seed safely at any time:

```powershell
python manage.py seed_reference_data
```

### 1. Fixed the Business model startup issue

The `businesses/models.py` file previously contained test code and imported `Business` from itself, preventing Django from starting.

It now contains a complete `Business` model with:

- UUID primary key through `BaseModel`
- Name, slug, description, phone, email, logo, and owner fields
- Automatic unique slug generation
- Database indexes for slug and owner
- Ordering by business name

### 2. Fixed template startup

Removed the missing `core.context_processors.site` reference from Django settings.

Added the shared template components used across the project:

- `templates/components/navbar.html`
- `templates/components/footer.html`
- `templates/components/intent_icon.html`
- `templates/components/place_card.html`
- `templates/components/form_field.html`

### 3. Restored the homepage

The homepage now renders successfully and shows:

- KigaliSpots navigation
- Search and category discovery
- Fresh places section
- Intent and zone browsing
- Business registration call-to-action
- Footer links

## Project Structure

```text
kigalispots/
  manage.py
  kigalispots/
    settings.py
    urls.py
    wsgi.py
  accounts/
  businesses/
  core/
  intents/
  places/
  templates/
  scripts/
```

## Development Commands

Run Django checks:

```powershell
python manage.py check
```

Apply migrations:

```powershell
python manage.py migrate
```

Validate templates:

```powershell
python kigalispots\scripts\validate_templates.py
```

Start the website:

```powershell
python manage.py runserver 127.0.0.1:8000
```

Open:

```text
http://127.0.0.1:8000
```