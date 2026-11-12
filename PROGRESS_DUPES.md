# Duplicate-Identifier Handling Audit & Progress (PROGRESS_DUPES.md)

Audit date: 2026-11-12
Status Legend:
- [x] DONE: Fully implemented, audited, and verified with automated tests
- [~] PARTIAL: Partially implemented, needs fixes or missing edge-case coverage
- [ ] MISSING: Not yet implemented

---

## 1. Audit Findings: Where Identifiers Are Checked or Stored

### A. Model Fields & Database Constraints
| Entity | Field | Current Model Definition | DB Constraint Status | Required Policy & Migration |
|---|---|---|---|---|
| `auth_user` | `username` | `CharField(max_length=150, unique=True)` | Standard case-sensitive or DB collation unique | Case-insensitive lower(username) unique check + DB index |
| `auth_user` | `email` | `EmailField(max_length=254)` | **NO unique constraint in Django User** | Case-insensitive lower(email) uniqueness enforced in app + DB constraint |
| `UserProfile` | `phone` | `CharField(max_length=15, blank=True)` | **NO unique constraint** | Normalized E.164 (+91XXXXXXXXXX) uniqueness enforced in app + DB constraint |
| `Restaurant` | `name` | `CharField(max_length=200)` | No unique constraint (slug is unique) | Unique constraint / case-insensitive check including soft-deleted |
| `Restaurant` | `slug` | `SlugField(unique=True, blank=True)` | Unique constraint | Excluded from SoftDeleteManager query by default |
| `UserProfile` | `fssai_number` | `CharField(max_length=14, blank=True)` | No unique constraint | Uppercase 14-digit uniqueness check including soft-deleted |
| `RiderProfile`| `vehicle_number` | `CharField(max_length=50, blank=True)` | No unique constraint | Normalized uppercase vehicle plate uniqueness check |

### B. Custom Managers Hiding Deleted Rows
- `Restaurant.objects` uses `SoftDeleteManager(filter(is_deleted=False))`. `Restaurant.all_objects` exists but uniqueness checks were incorrectly querying `Restaurant.objects`, missing soft-deleted restaurants and causing `IntegrityError` 500s on duplicate slugs/names.
- `UserProfile.is_deleted` and `User.is_active=False`: `User.objects` does not exclude soft-deleted profiles by default, but individual queries inconsistently checked `is_active` or ignored `profile.is_deleted`.

### C. Serializers & Validators
- `RegisterSerializer`: Checked username against `User.objects.filter`, but did NOT check email or phone uniqueness in `validate()`. Failed to return multi-field duplicate errors simultaneously.
- `SuperAdminUserListCreateView`: Checked fields sequentially rather than accumulating all conflicting fields. Returned plain strings instead of structured `{errors: {...}, code: "duplicate", details: {...}}`.
- `SuperAdminUserDetailView.patch` (Edit user): Did not check if updated email/username/phone conflicted with existing or soft-deleted accounts.
- `CheckAvailabilityView`: Only supported `username` and `email` on `auth/check-availability/`. Did not support `phone`. Did not have admin version returning user ID and active/deleted reason.

### D. Settings & Policy
- `PlatformSetting`: Missing `identifier_retention_days` (default 30, range 0 to 365).
- Missing command `release_deleted_identifiers` for scheduled or lazy release of expired soft-deleted user identifiers.

---

## 2. Test Matrix (TC959 - TC989 & E2E-D1 - E2E-D4)

| Test ID | Description | Status |
|---|---|---|
| TC959 | Reproduce bug: after soft delete, creating the same username, email, phone returns clear field errors (never 500 or empty) | [ ] MISSING |
| TC960 | Public registration with deleted user's email returns generic "already registered" and does not reveal deletion | [ ] MISSING |
| TC961 | Public registration with deleted user's phone and username behaves the same way | [ ] MISSING |
| TC962 | Super admin create with deleted user's email shows deleted-account message with date, release date, can_restore | [ ] MISSING |
| TC963 | Super admin create with active user's email shows existing user's name and role | [ ] MISSING |
| TC964 | All conflicting fields are reported together in a single response | [ ] MISSING |
| TC965 | Uniqueness is case-insensitive for username and email | [ ] MISSING |
| TC966 | Phone matches across +91, 0, and plain 10-digit formats | [ ] MISSING |
| TC967 | Vehicle number and FSSAI duplicates after delete are reported clearly | [ ] MISSING |
| TC968 | Database constraints block race condition duplicates: 1 succeeds, 1 gets 400 (never 500) | [ ] MISSING |
| TC969 | IntegrityError is converted to field error on every create and update endpoint | [ ] MISSING |
| TC970 | Availability endpoint (public) answers true or false, debounced and throttled | [ ] MISSING |
| TC971 | Availability endpoint (admin) returns reason (active/deleted) and user id | [ ] MISSING |
| TC972 | Restore deleted user: identifiers active again and duplicate blocked | [ ] MISSING |
| TC973 | Release identifiers now: needs reason, audited, blocked for users with history unless anonymized | [ ] MISSING |
| TC974 | Anonymize keeps old orders, earnings, audit rows intact and frees identifiers | [ ] MISSING |
| TC975 | After release, same email, phone, username can be used by new user | [ ] MISSING |
| TC976 | Hard delete is allowed only for users with no history | [ ] MISSING |
| TC977 | Retention setting 0 frees identifiers at once; 30 keeps reserved 30 days; invalid values rejected | [ ] MISSING |
| TC978 | release_deleted_identifiers anonymizes only users past retention period and is idempotent | [ ] MISSING |
| TC979 | Lazy release when duplicate hits expired retention user, then create succeeds | [ ] MISSING |
| TC980 | Deleting owner reserves restaurant name & FSSAI; deleting rider reserves vehicle number | [ ] MISSING |
| TC981 | Data migration normalizes existing identifiers and reports duplicates without crashing | [ ] MISSING |
| TC982 | CSV import reports duplicate rows (active and deleted) in dry run and commits nothing on errors | [ ] MISSING |
| TC983 | Edit user: changing email to one used by active or deleted user shows clear error | [ ] MISSING |
| TC984 | Register form shows inline errors under right fields, focus moves to first invalid field, values kept | [ ] MISSING |
| TC985 | Admin Create user drawer shows deleted-account banner with Restore and Release buttons | [ ] MISSING |
| TC986 | Network error and 500 show retry message, never silent failure | [ ] MISSING |
| TC987 | Non-admin roles get 403 on restore, release, and admin availability endpoint | [ ] MISSING |
| TC988 | Every delete, restore, release, and anonymize action writes audit row with before, after, reason | [ ] MISSING |
| TC989 | Error messages and banner work at 390px, dark mode, screen reader accessible | [ ] MISSING |
| E2E-D1 | Admin creates user "Arun", deletes user, re-creates Arun: clear errors appear, Restore brings Arun back | [ ] MISSING |
| E2E-D2 | Admin deletes Arun again, releases identifiers with reason, creates new user with same email/phone | [ ] MISSING |
| E2E-D3 | Visitor registers with deleted user's email: generic message appears, deletion not revealed | [ ] MISSING |
| E2E-D4 | Two browsers submit same new email at same moment: one succeeds, one gets duplicate error | [ ] MISSING |
