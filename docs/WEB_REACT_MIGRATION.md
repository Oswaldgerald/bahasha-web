# Bahasha web: React migration

React owns the browser interface. Django owns authentication, authorization,
church scope, validation, persistence, and business rules. Serve both from the
same origin. Keep the Flutter bearer-token API at `/api/v1/` unchanged.
See the [frontend folder guide](../frontend/README.md) for source ownership
and build entry points.

## Current state and migration order

These are browser workflows, not one migration per template. API paths below
are relative to `/web-api/v1/`. All eight UI phases are implemented.

| Phase | Module | Current state | Django API needed |
| --- | --- | --- | --- |
| 1 | Staff shell and dashboard | React at `/web/dashboard/`; other staff pages still use the legacy shell | `GET session/` for identity, capabilities, and workspace; `GET dashboard/` for scoped totals, active period, category performance, and recent activity |
| 2 | Member management | React directory, approvals, Add/Edit, profile, print card, and CSV importer | `members/` list/create, `members/{id}/` profile/update, `members/form/` and `members/{id}/form/` options, approval queue and review, and `members/csv/` upload/configuration plus template and export downloads |
| 3 | Church configuration | React Church Settings, workspace selection, Church Groups, and Jumuiya | `configuration/churches/`, `configuration/groups/`, and `configuration/jumuiya/` directories and writes; each has create/edit form options. `POST configuration/workspace/` changes the superuser's browser workspace. |
| 4 | Users and accounts | React user directory, multi-role forms, account actions, self-profile/photos, password change, and public recovery | `accounts/users/` and its form/action endpoints; `accounts/session/`, `accounts/profile/`, `accounts/password/`, and `accounts/recovery/` |
| 5 | Finance setup | React categories, financial years, contribution weeks, and annual targets | `finance-setup/{kind}/` directories and writes, scoped form options, `finance-setup/weeks/generate/` and week actions. Django calculates pledge totals and balances. |
| 6 | Contributions and Excel | React contribution tabs, manual entry/edit, upload history, and batch preview | `contributions/` for filtered records and manual entry; scoped form options; `contributions/uploads/` for multipart validation and history; batch detail and POST approval |
| 7 | Reports, notifications, and audit | React printable contribution summary, member statements, weekly collections, notification list/compose, and read-only audit log | `reports/summary/`, `reports/member-statement/`, `reports/weekly-collection/`, `notifications/`, `notifications/form/`, and `audit/` |
| 8 | Public auth cleanup | React sign-in, registration, registration confirmation, and password recovery | Django retains the confirmation session guard and password reset token checks. The existing sign-in and registration submission URLs remain compatible. |

Django Admin at `/admin/` is a separate maintenance interface, not part of this
product UI migration. Leave it available to authorized administrators.

## API boundaries

- Use Django Ninja for new web contracts under `/web-api/v1/` with separate
  OpenAPI documentation. Existing browser JSON endpoints are
  `POST /web-api/session/login/` and `POST /web-api/members/register/`;
  registration uses multipart data for the photo.
- Use Django session cookies and CSRF protection for browser writes. Return
  structured errors to React: unauthenticated, forbidden, validation, and
  conflict responses must be distinguishable from one another.
- The workspace middleware applies the same scope to `/web/` and
  `/web-api/v1/`: assigned church for staff, and the selected or sole active
  church for superusers, with an all-churches mode for superusers.
- React can show or hide actions using session capabilities. Django must enforce
  the same rules on every list, detail, write, download, and photo endpoint.
  Inherited churches must be resolved server-side, not trusted from form data.
- Reuse member, contribution, and Excel services. Keep balance calculations,
  approval, and payment settlement on the backend. Return money as decimal
  strings and let React format it for display.
- Keep working routes during the transition. Replace a screen only after
  checking its role permissions, feature parity, errors and empty states,
  keyboard flow, and desktop/mobile layout. Live payment activation is separate
  from this migration.

## First implementation

The staff dashboard has its own API documentation at `/web-api/v1/docs`.
Both endpoints use the existing Django session and return 401 without a
session and 403 without a staff role. The directory and approvals now share
this shell; approval/rejection requires CSRF and returns 409 for an application
that is no longer pending. The staff editor submits multipart data to the
existing Django forms; photos remain private and CSV imports are atomic.
Public registration and its pending-approval confirmation are React.
Church configuration now shares the React shell and retains the server-side
workspace inheritance rules. Accounts use existing Django forms and targeted
staff reset emails. Public recovery retains Django's session-bound reset
verification. Finance setup keeps active/current weeks at the top before
pagination and computes annual pledges from each financial year's Sundays.
The contribution workspace separates workbook validation from approval and
keeps posted online payments out of the web editor. Reports print the selected
scoped data. Notification publishing preserves the mobile inbox audience and
records the audit event transactionally.
