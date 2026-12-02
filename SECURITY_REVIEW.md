# KigaliSpots Security Review

Review date: 2026-11-26

## Findings

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟠 HIGH | kigalispots/places/models.py | 76 | Public queryset did not exclude suspended/rejected businesses or inactive zones | 9/10 |
| 2 | 🟡 MEDIUM | kigalispots/intents/views.py | 24 | Direct intent URLs and zone choices could expose inactive reference records | 9/10 |
| 3 | 🟡 MEDIUM | kigalispots/places/views.py; kigalispots/templates/places/detail.html | 132; 148-152 | Pending/rejected photos could be rendered publicly | 9/10 |
| 4 | 🟡 MEDIUM | kigalispots/places/admin.py | 168 | Accepted corrections did not apply validated field changes or prevent repeat review | 9/10 |
| 5 | 🟡 MEDIUM | kigalispots/core/views.py; kigalispots/core/utils.py | 9; 61 | Public navigation counts did not use complete public lifecycle rules | 9/10 |

## Remediation

All findings have been remediated:

1. `PlaceQuerySet.public()` now requires published, verified, active-zone listings and excludes suspended/rejected businesses.
2. Inactive intents and zones are excluded from direct and navigation queries.
3. Place detail prefetches only approved photos.
4. Admin correction acceptance applies supported place/business fields inside a transaction and ignores already-reviewed corrections.
5. Intent, zone, category, and amenity counts use public lifecycle filters and exclude inactive zones/reference records.

## Verification

- Django system checks pass.
- 38 targeted Django tests pass.
- Migration drift: none.
