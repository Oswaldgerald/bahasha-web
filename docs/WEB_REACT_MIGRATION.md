# Bahasha web: React migration

React owns the browser interface. Django owns authentication, authorization,
church scope, validation, persistence, and business rules. Serve both from the
same origin. Keep the Flutter bearer-token API at `/api/v1/` unchanged.

## Current state and migration order

These are browser workflows, not one migration per template. The proposed API
paths below are relative to `/web-api/v1/` and do not exist yet.

| Phase | Module | Current state | Django API needed |
| --- | --- | --- | --- |
| 1 | Staff shell and dashboard | Django sidebar, navbar, footer, workspace indicator, and dashboard | `GET session/` for identity, capabilities, and workspace; `GET dashboard/` for scoped totals, active period, category performance, and recent activity |
| 2 | Member management | Django list, profile, print card, Add/Edit forms, approvals, and CSV tools | `members/` list/create, `members/{id}/` detail/edit, scoped form options, approval/rejection, photo, CSV template/import/export |
| 3 | Church configuration | Django church settings, workspace selection, church groups, and Jumuiya | Church profile and workspace endpoints, plus group and Jumuiya lists and forms |
| 4 | Users and accounts | Django user list, multi-role forms, activate/deactivate, staff reset action, self-profile and password change | Users and role options, account actions, self-profile/photo, password change and recovery |
| 5 | Finance setup | Django category, financial-year, contribution-week, and annual-target screens | Scoped lists and forms, week generation/activation/closure, member pledges, and server-calculated target results |
| 6 | Contributions and Excel | Django contribution tabs, manual entry/edit, upload preview/history, and approval | Filtered contribution list and edit endpoints; multipart upload, row validation results, and explicit approval/posting |
| 7 | Reports, notifications, and audit | Django contribution summary, member statements, weekly collection, notification list/compose, and audit log | Filtered report data and print views, scoped notification list/create, and paginated audit data |
| 8 | Public auth cleanup | Sign-in and registration are React. Registration confirmation and password recovery pages still use Django templates. | Move confirmation and recovery UI to React; keep email and token verification in Django. Integrate the two existing browser endpoints into the versioned contract when their consumers can move together. |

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
- Apply workspace resolution to the new browser API namespace before exposing
  staff records. Currently the superuser working church is resolved only for
  paths starting with `/web/`. Test assigned staff, superusers in one-church
  mode, superusers with a selected workspace, and cross-church access.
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

Start with `GET /web-api/v1/session/` and the scope regression tests, then expose
dashboard data using shared backend queries and mount the first authenticated
React screen. Follow it with the member list and approvals, then Add/Edit Member.
This checks the read and write patterns on real workflows before migrating
financial screens.
