# PROGRESS_USERS.md: All Riders Panel & Super Admin User CRUD

Generated: 2026-11-10

## Executive Audit Summary

| Component | Status | Existing Assets | Work Required |
|---|---|---|---|
| **RiderBoard Model & Trigger** | MISSING | `Order` model, `OrderEvent`, `Notification` | Create `RiderBoard` model, populate snapshot on order creation (`status='PLACED'`), notify superadmin & restaurant owner |
| **GET /api/superadmin/orders/<id>/riders/** | MISSING | `dispatch.py` proximity calculation, `haversine` | Bounding box + haversine, eligibility check (status, GPS, order stacking, cash-in-hand limit), reason tagging, 3s cache, constant queries |
| **GET /api/owner/orders/<id>/riders/** | MISSING | `OwnerOrderDetailView` | Limited view (no phone, no exact coords, no vehicle number), owner ownership validation |
| **Dispatch Actions API (Superadmin & Owner)** | PARTIAL | `dispatch_order_wave`, `manual_dispatch_rider` | Support modes `selected`, `auto`, `direct` (60s accept window, superadmin only), reason requirement for direct assignment & override, audit logging |
| **Phone Masking & Audit Reveal** | MISSING | User masking in telemetry | Mask phone numbers (98******10), reveal endpoint with required reason and AuditLog entry |
| **Rider Announcement / Notify All** | MISSING | `AdminAlert`, `Notification` | Endpoint to broadcast announcement to approved riders when no riders are online |
| **Super Admin User List & Filters** | PARTIAL | `SuperAdminUserListCreateView` (basic role filter) | Add status filter (`ACTIVE`, `PENDING`, `SUSPENDED`, `DEACTIVATED`, `DELETED`), email verified filter, sorting, pagination 20, CSV export |
| **Super Admin User Creation** | PARTIAL | Basic `User.objects.create_user` | Strict validation matching `RegisterSerializer` (disposable domains, reserved usernames, phone format, coordinates, FSSAI), `send_welcome_email`, password generator |
| **Super Admin User Detail & Edit** | PARTIAL | `SuperAdminUserDetailView` | Add wallet balance, order count, status history, optimistic concurrency (409 on stale edit), role change guard |
| **Password Reset & Must Change Flag** | PARTIAL | `SuperAdminUserResetPasswordView` | Generate temporary password option, email notification, `must_change_password` flag |
| **Deactivate / Reactivate / Unlock** | PARTIAL | `SuperAdminUserDeactivateView`, `ReactivateView` | Audit logging with required reason, notification emails, last superadmin protection, cannot deactivate self |
| **Force Logout & Token Invalidation** | MISSING | SimpleJWT | Blacklist / invalidate refresh and access tokens, bump token version or blacklist entries |
| **Soft Delete, Trash & Restore** | PARTIAL | `SoftDeleteModel` on restaurants/items | Integrate soft delete on `User` / `UserProfile`, Trash view, Restore endpoint, 30-day hard delete guard |
| **Bulk User Operations** | MISSING | None | `POST /api/superadmin/users/bulk/` (`deactivate`, `reactivate`, `delete`, `restore`, `export`) with AuditLog |
| **CSV User Import** | MISSING | None | Transactional CSV import with dry run and row-by-row error report |
| **Frontend All Riders Panel (Superadmin)** | MISSING | Live orders table | Auto-opening drawer, Google Maps view, radius slider, around toggle, rider rows with eligibility & status, dispatch strip |
| **Frontend All Riders Panel (Owner)** | MISSING | Owner orders table | Owner-specific limited drawer (no phone/coords/vehicle number) |
| **Frontend Super Admin Users Page** | PARTIAL | `Users.jsx` (basic table and create drawer) | Role tabs with counts, Trash tab, CSV import/export, password generator with strength meter, detail drawer |
| **Automated Test Suite (TC716 - TC769 & E2E)**| MISSING | TC001 - TC715 passing | Write TC716-TC739 (Riders Panel), TC740-TC769 (User CRUD), E2E-X1-E2E-X4 |

---

## Detailed Item Checklist

### Part 1: All Riders Panel When Order Placed
- [ ] **RiderBoard Model**: Model storing order, snapshot JSON of riders/distance/eligibility, created_at.
- [ ] **Order Creation Trigger**: Update `OrderCreateView` to create `RiderBoard` snapshot and notify superadmin + restaurant owner.
- [ ] **Super Admin Riders List Endpoint**: `GET /api/superadmin/orders/<id>/riders/?scope=nearby|all&radius_km=&around=&q=`.
- [ ] **Owner Riders List Endpoint**: `GET /api/owner/orders/<id>/riders/` (scoped to restaurant owner, limited fields).
- [ ] **Dispatch Endpoint**: `POST /api/superadmin/orders/<id>/dispatch/` and `POST /api/owner/orders/<id>/dispatch/` with modes `selected`, `direct`, `auto`.
- [ ] **Direct Assignment 60s Timer**: Direct assignment sets offer with 60s expiry.
- [ ] **Phone Reveal Endpoint**: Superadmin only, reason required, audit logged.
- [ ] **Notify Riders Action**: Send alert/notification to all approved riders if 0 available.
- [ ] **Frontend SuperAdmin Live Orders Integration**: "Riders" button on order cards, auto-open toggle, styled map + riders list.
- [ ] **Frontend Owner Live Orders Integration**: "Riders" button on owner order cards with limited view.

### Part 2: Super Admin User CRUD
- [ ] **Model Updates**: Token version / last logout timestamp for force logout, soft delete timestamp and actor on User/UserProfile.
- [ ] **User Validation Integration**: Wire `validators.py` into `SuperAdminUserListCreateView`.
- [ ] **Welcome & Notification Emails**: HTML emails for account creation (with temporary credentials), password reset, deactivation, reactivation.
- [ ] **Optimistic Concurrency**: Timestamp or version check returning 409 on stale edits.
- [ ] **Force Logout View**: Invalidate tokens on `POST /api/superadmin/users/<id>/force-logout/`.
- [ ] **Soft Delete & Trash Views**: `DELETE /api/superadmin/users/<id>/`, `POST /api/superadmin/users/<id>/restore/`, `GET /api/superadmin/users/trash/`.
- [ ] **Hard Delete Protection**: Hard delete allowed only from trash after 30 days and if user has 0 financial/order/audit records.
- [ ] **Bulk Operations View**: `POST /api/superadmin/users/bulk/`.
- [ ] **CSV Import View**: `POST /api/superadmin/users/import-csv/` with dry-run mode and detailed validation reporting.
- [ ] **CSV Export**: Include role data, formatted dates, sanitized outputs.
- [ ] **Frontend Users UI Overhaul**: Role tabs with counts, Trash tab with Restore, CSV Export/Import buttons, Password Generator modal/tool, Map Pin Picker, Detail Drawer with Audit History.

### Part 3: Automated Tests
- [ ] **TC716 - TC739**: Backend All Riders Panel test cases.
- [ ] **TC740 - TC769**: Backend User CRUD test cases.
- [ ] **E2E-X1 - E2E-X4**: End-to-end Playwright tests.
