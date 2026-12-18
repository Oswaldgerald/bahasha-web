# Bahasha public launch handoff

The React web app uses Django Ninja for its backend. The Flutter API is a
separate contract; preserve it when changing web routes and settings. Work on
`develop` and use staging before promoting to `main`.

## Implemented and verified

- `compose.launch.yml` and `config/settings_launch.py` are the opt-in launch
  profile. Gunicorn binds to host loopback, Redis is private, and the profile
  refuses unsafe settings and enabled payments. The local Compose workflow is
  unchanged.
- `users/rate_limits.py` uses Redis in launch deployments for public account
  actions (login, registration, recovery, password setup) and for staff
  password setup/reset. Configure the exact trusted proxy peer CIDR as seen by
  Django. If the limiter is unavailable, protected actions return 503.
- The web Swagger UI and web schema are unavailable with debug disabled. The
  mobile API and its OpenAPI schema were not changed.
- `make test` passed 193 tests. A disposable Redis instance confirmed that
  counters increment across two separate processes. Django's deployment check
  reported only the intentionally deferred HSTS subdomain and preload warnings.

## Resume here

1. Provision staging with a separate PostgreSQL database and media volume,
   HTTPS hostname, reverse proxy, and SMTP relay. Follow [the launch
   checklist](PUBLIC_LAUNCH.md). Do not commit secrets or copy production member
   data into staging.
2. Verify end to end: sign-in, registration and approval, password recovery,
   initial password setup for an imported member, and Excel posting. Verify
   actual email delivery and HTTPS links, independent limits from two clients,
   Django Admin edge throttling, and that mobile routes still work.
3. Take a paired database/media backup and verify a restore in an isolated
   stack. Agree on who owns release, monitoring, and rollback before publishing.
4. Keep `PAYMENTS_ENABLED=False` for the public launch. Treat live payment
   activation as a separate rollout with provider and reconciliation checks.

No public deployment, SMTP delivery, or restore drill was performed as part of
this preparation. Check `git status` and the latest commit before resuming.
