# Bahasha System

Bahasha is a Django application for church membership and contribution management. It includes member approval, contribution periods, annual targets, Excel contribution imports, reporting, notifications, audit logs, and session authentication.

## Architecture

- Django 6
- PostgreSQL 17
- Gunicorn and WhiteNoise for production
- Docker Compose for local and production-like environments
- PostgreSQL for development, production, and isolated test databases

Web request handlers live with the Django app that owns the feature. `web/urls.py`
is the routing table only; it must not contain business or presentation logic.

- `dashboard/views.py` - dashboard aggregation
- `members/views.py` and `members/services.py` - member workflows and state changes
- `members/forms.py` - member account, photo, and church placement forms
- `users/forms.py` - reusable user profile and international phone forms
- `contributions/views.py` and `contributions/services.py` - contribution workflows
- `excel_uploads/views.py` - contribution upload workflows
- `reports/views.py` - contribution and member reports
- Each remaining feature uses its own `<app>/views.py` module

When adding a page, place its view and domain-specific forms in the owning app,
then reference its view module explicitly from `web/urls.py`. Forms shared across
multiple features remain in `web/forms.py`.

## Quick Start

Create the local environment file:

```sh
cp .env.example .env
```

Replace the placeholder secrets in `.env`, then start the production-like stack:

```sh
make up
```

The application is available at `http://localhost:${WEB_PORT}`. The default development port is `8000`; change `WEB_PORT` in the private `.env` when another port is required.

Useful routes:

- `/` - sign in
- `/password-reset/` - request a password reset email
- `/web/dashboard/` - application dashboard
- `/admin/` - Django administration
- `/health/` - application and database readiness
- `/api/v1/health` - member API and database readiness
- `/api/v1/docs` - interactive API documentation in development
- `/api/v1/openapi.json` - OpenAPI schema

Use **Configuration > Church Settings** to manage church details. Church staff
inherit the church assigned to their account. When only one church is active,
system administrators inherit it automatically. With multiple active churches,
system administrators can select a working church for their session or choose
**All churches**. When a church is in scope, forms pre-fill it as read-only and
operational lists and reports are scoped to it.

The versioned, member-scoped mobile API is implemented with Django Ninja. It uses
short-lived opaque access tokens, rotating refresh tokens stored only as hashes,
public UUIDs, church and member ownership enforcement, and explicit request IDs.
It currently provides authentication, member profile and photo operations,
bootstrap data, configurable contribution-category cards, weekly status, targets,
contribution history, notifications, and device registration.

The normative mobile HTTP contract is documented in
[`docs/API_V1.md`](docs/API_V1.md). Architecture, authorization boundaries,
prerequisite model work, and the phased Django Ninja rollout are documented in
[`docs/API_DESIGN.md`](docs/API_DESIGN.md). Live mobile payments remain disabled
until operator settlement verification and reconciliation are complete. Local
development can enable the JSON-backed payment simulator to create, poll, and
settle weekly payment intents through the same mobile API contract. Durable intents,
allocations, provider attempts, replay-protected callback records, guarded state
changes, and atomic weekly contribution posting are implemented.
Vodacom M-Pesa, Airtel Money, and Mixx by Yas are encapsulated behind the same
provider-neutral payment interface. Provider selection, configuration, and
activation gates are documented in
[`docs/PAYMENT_PROVIDERS.md`](docs/PAYMENT_PROVIDERS.md); M-Pesa-specific details
remain in [`docs/MPESA_PROVIDER.md`](docs/MPESA_PROVIDER.md).

Contribution categories are already church-specific and configurable in the web
application. Administrators can control each mobile card's labels, icon, color,
order, visibility, payment availability, catch-up behavior, frequency, and amount
guidance. Churches created through the web interface receive the standard Ahadi,
Jengo, Uwakili, Jumuiya, and Mavuno categories as editable defaults.

## Development

Start the development stack with source mounting and Django auto-reload:

```sh
make dev
```

To run the same stack on a different web port without changing its data, use:

```sh
make dev-port PORT=8000
```

The port only controls where the Docker web container is exposed. PostgreSQL data
and uploaded media remain in the same Compose volumes. Do not start this project
with a bare `python manage.py runserver`: it does not load `.env` and may otherwise
connect to an unrelated PostgreSQL service installed on the host.

Common commands:

```sh
make logs
make check
make test
make makemigrations
make migrations
make superuser
make shell
make down
```

From the project directory, `make test` builds the current source and runs
Django against a separate PostgreSQL database named `test_<POSTGRES_DB>`.
The application database is not modified. GitHub Actions uses a disposable
PostgreSQL 17 service. Test email and uploaded files are kept in memory.

To run tests directly from the virtual environment, first point all five
`POSTGRES_*` connection variables at a development PostgreSQL instance and
set a test-only `DJANGO_SECRET_KEY`. The database user must be allowed to
create databases. Then run:

```sh
DJANGO_DEBUG=False PAYMENT_PROVIDER_MODE=live venv/bin/python manage.py test --settings=config.settings_test
```

When dependencies change, rebuild the image with `make up` or `make dev`.

## Frontend Structure

The React migration starts with public authentication. `frontend/src/login.jsx`
owns the sign-in screen and submits JSON to Django at `/web-api/session/login/`.
Django serves the asset shell and keeps session authentication and CSRF checks.
See [the web migration inventory and API rollout](docs/WEB_REACT_MIGRATION.md)
for the remaining modules and their backend contracts.
`frontend/src/registration.jsx` renders the public registration form and submits
multipart data to `/web-api/members/register/`. Django supplies the field choices,
validates both forms, handles sessions, and enforces member approval. Staff pages still use Django
templates and will migrate separately from the Flutter API.
Docker builds the bundle automatically, including for `make test` and `make up`.
After editing React source, rebuild the Compose web image with `make dev` or
`make up`. For Django outside Docker, run `npm --prefix frontend ci` and
`npm --prefix frontend run build`. Django discovers the bundle in
`frontend/dist` when it starts.

The shared page shell lives in `templates/base.html`, with navigation, top bar, and footer in `templates/partials/`. Templates contain structure only; reusable presentation and behavior live under `static/`:

- `static/css/base.css` - typography, cards, buttons, and shared utilities
- `static/css/layout.css` - collapsible sidebar, mobile drawer, top bar, and page headers
- `static/css/forms.css` and `static/css/tables.css` - reusable form, list toolbar, responsive table, status, and action patterns
- `static/css/dashboard.css`, `reports.css`, `notifications.css`, and `profile.css` - feature styles
- `static/css/members.css` - member list, form, and profile styles
- `static/css/users.css` - user account list, filters, responsive rows, and form styles
- `static/css/categories.css` - configurable contribution-category cards and editor
- `static/css/member-card.css` - member card styles loaded only by that page
- `static/css/printing.css` - print-only behavior
- `static/js/app.js` - icons, printing, and progress bars
- `static/js/navigation.js` - persisted desktop sidebar and mobile drawer behavior
- `static/js/dropdowns.js` - reusable accessible dropdown menus and dismissal behavior
- `static/js/forms.js` - progressive enhancement for Django select fields
- `static/js/profile.js` - profile picture preview and removal behavior
- `static/js/members.js` - member workflow confirmation and dependent selectors
- `static/js/categories.js` - live preview for configurable mobile category cards
- `static/js/lists.js` - reusable confirmation behavior for list actions

Shared form markup lives in `templates/partials/form_field.html`,
`form_toggle.html`, `form_section_header.html`, and `form_actions.html`. Use these
partials for administrative create and edit screens so labels, Swahili captions,
validation, switches, and action placement remain consistent.

List views use `web.pagination.paginate_queryset` together with the
`render_pagination` template tag. The shared paginator preserves active query
filters while navigating between pages. Enhanced select fields are searchable by
default; add `data-searchable="false"` only where native non-search behavior is
intentional.

Lucide and Choices.js are pinned and vendored under `static/vendor/`, including their licenses. This keeps icons and enhanced dropdowns available without a runtime CDN dependency.

Profile pictures are stored in the persistent Docker media volume and served through an authenticated route. They are not exposed by a public media directory.

Password reset emails use Django's console email backend during local development,
so reset links appear in the web container logs. Production deployments must set
the `EMAIL_*` and `DEFAULT_FROM_EMAIL` values documented in `.env.example` to a
working SMTP account.

Phone forms store normalized international numbers. Country selectors use the shared
Choices.js enhancement, with Tanzania first and searchable country names and calling codes.

Member Management supports transactional CSV import and church-scoped CSV export.
CSV files deliberately exclude usernames, passwords, profile photos, and church-group
memberships. Imported accounts receive an internal username and an unusable password
until the member creates one. In Users & Roles, a church administrator can use
**Send setup link** for an active, approved member with an email address. The
email contains the generated username and a first-password link. If the email
is missing, update it on the member profile first. No passwords are sent by
email or added to the CSV. Configure SMTP before inviting real members.

Use `{% block extra_css %}` and `{% block extra_js %}` in page templates when a feature needs isolated assets. Avoid inline styles and event handlers so browser issues remain easy to trace.

## Contribution Integrity

All contribution write paths must use `contributions.services.save_contribution` or `save_contributions`. The service validates domain relationships, derives the member's Bahasha number, saves atomically, and recalculates annual target totals from posted contributions. Web forms, Excel imports, future mobile APIs, and payment callbacks must not update cached target totals directly.

## Environment

`.env` contains secrets and machine-specific values and must never be committed. `.env.example` documents all supported settings.

For local HTTP development, keep secure cookies, HTTPS redirects, and HSTS disabled. Enable them in production only when the application is served behind a correctly configured HTTPS reverse proxy.

## Production Image

Use the [public launch checklist](docs/PUBLIC_LAUNCH.md) for the strict Compose
profile, HTTPS proxy, rate limits, SMTP, and backup/restore verification.

Log in to Docker Hub:

```sh
docker login
```

Build for a typical Ubuntu server and push both a rollback tag and `latest`:

```sh
DOCKERHUB_REPO=<dockerhub-user-or-org>/bahasha-system ./scripts/push-dockerhub.sh v1.0.0
```

For an ARM Ubuntu server:

```sh
DOCKERHUB_REPO=<dockerhub-user-or-org>/bahasha-system PLATFORM=linux/arm64 ./scripts/push-dockerhub.sh v1.0.0
```

Always deploy an immutable version tag in production. Keep `latest` as a convenience pointer, not as the only rollback reference.
