# Public launch checklist

Use a staging deployment first, with synthetic accounts and a separate database.
The first release uses `config.settings_launch` and keeps live payments off.
Do not point Gunicorn, PostgreSQL, Redis, or the media volume at the public
internet. The launch Compose override publishes Gunicorn on loopback only.

## Configure the host

1. Use a host-level reverse proxy with a valid certificate, and redirect external
   HTTP traffic to HTTPS. Restrict the upstream to `127.0.0.1:8000` (or your
   configured port). The proxy must overwrite, not append, `X-Forwarded-Proto`
   and `X-Real-IP` using values it verifies itself. For a direct Nginx edge:

   ```nginx
   proxy_pass http://127.0.0.1:8000;
   proxy_set_header Host $host;
   proxy_set_header X-Forwarded-Proto $scheme;
   proxy_set_header X-Real-IP $remote_addr;
   ```

2. Set `DJANGO_TRUST_HTTPS_PROXY=True`. Set
   `BAHASHA_AUTH_TRUSTED_PROXY_NETWORKS` to the exact reverse-proxy peer address
   Django sees, as a CIDR (a single IPv4 peer is a `/32`). With Docker port
   forwarding this can be the bridge gateway, not the host's loopback address.
   Verify two external clients get independent IP limits in staging. Never
   trust arbitrary forwarded addresses. Configure the edge to rate-limit Django
   Admin login and to limit request bodies (e.g. 8 MB for the 5 MB upload forms).
3. Set `DJANGO_DEBUG=False`, a unique strong `DJANGO_SECRET_KEY` and PostgreSQL
   password, explicit `DJANGO_ALLOWED_HOSTS` (including localhost/127.0.0.1 for
   the internal health check), and your HTTPS origin in
   `DJANGO_CSRF_TRUSTED_ORIGINS` if the proxy/origin layout calls for it.
4. Set `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`,
   `CSRF_COOKIE_SECURE=True`, and a positive `SECURE_HSTS_SECONDS`.
   Start with a short HSTS period in staging; increase it after verification.
   Do not enable include-subdomains or preload without checking every subdomain.
5. Set a real SMTP host, username, password and verified `DEFAULT_FROM_EMAIL`.
   Enable exactly one of `EMAIL_USE_TLS` or `EMAIL_USE_SSL` per the relay.
   The console email backend is not allowed in the launch profile.
   To let members and pending applicants request verification codes by email, set
   `BAHASHA_APPLICATION_EMAIL_VERIFICATION=True` after confirming SMTP delivery.
   On Registration > Existing Member, search by Bahasha number or registered
   phone using a test record with an email on file, then enter the code.
   Keep shared Redis rate limiting enabled. Email verification does not approve
   membership, and the church-office option remains available.
   Rejected applicants must verify a code sent to the email on their previous
   application before resubmitting. Applicants without access to that inbox
   should contact the church office.
   Keep `PAYMENTS_ENABLED=False` and `PAYMENT_PROVIDER_MODE=live`.

## Start and verify

```sh
docker compose -f compose.yml -f compose.launch.yml up -d --build --wait
docker compose -f compose.yml -f compose.launch.yml exec web python manage.py check --deploy
```

Check HTTPS redirects, secure cookie attributes, that web Swagger and schema
URLs return 404, and that the Flutter OpenAPI schema remains available. Keep
the internal health endpoint out of public routing if not needed. Run an
end-to-end smoke test: sign in, register, approve, request password recovery,
invite a CSV-imported member, then validate and post a small Excel batch.
Confirm the two emails arrive at controlled recipients and their links use the
public HTTPS hostname. Confirm the expired-link and throttling responses. No
live payment transaction should be possible. Review logs for unexpected 5xx,
SMTP errors and limiter failures; avoid logging reset-link URLs or bodies.

## Review opening balances before staff post

Annual targets keep opening balances in `opening_amount`, separate from posted
contributions. Older releases stored an opening only in the contributed total,
and the next posting for that target overwrites it. On any database that held
targets before this change, list the affected rows after migrating and before
finance staff post or edit anything:

```sh
docker compose -f compose.yml -f compose.launch.yml exec web python manage.py audit_opening_balances
```

The command is read-only. Confirm each `unexplained` amount with the church
before entering it as an opening contribution, so that money already posted is
not counted twice.

## Publish to Docker Hub

Add a Docker Hub access token for `gezward` with Read & Write access as
`DOCKERHUB_TOKEN` in GitHub **Settings > Secrets and variables > Actions**.
Do not put the token in `.env` or the repository.

After a push to `main`, the **Tests** workflow publishes
`gezward/bahasha:latest` and `gezward/bahasha:<full-commit-sha>` for
`linux/amd64` and `linux/arm64` only after the Django and browser jobs pass.
To publish the current `main` without another commit, select **Run workflow**
on **Actions > Tests** and choose `main`. Older queued runs skip publication
if `main` has already advanced.

Once the publish job is green, confirm the tag with
`docker buildx imagetools inspect gezward/bahasha:latest`. Keep the previous
release's commit tag or digest for rollback. In Dokploy, set the Docker Image
to `gezward/bahasha:latest` and deploy when ready. Image publication does not
trigger a deployment from this workflow.

## Backup and restore drill

Before migrating or releasing, take both a PostgreSQL dump and a media backup.
For a consistent pair, stop the web service in a maintenance window or use
coordinated snapshots. Store both encrypted off-host and restrict access:
they contain member information. Static assets are rebuilt, not restored.

```sh
umask 077
docker compose -f compose.yml -f compose.launch.yml stop web
docker compose exec -T db sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > bahasha-db.dump
docker compose -f compose.yml -f compose.launch.yml run --rm --no-deps \
  --entrypoint tar web -C /app/media -czf - . > bahasha-media.tgz
docker compose -f compose.yml -f compose.launch.yml up -d web
```

Check the dump and archive command exit codes before accepting the backup. Restore into an
isolated stack, never the running database. Use `pg_restore --exit-on-error
--no-owner` into an empty database and extract the media into the matching
volume before starting its web service. Test account login, member photos and
contribution/Excel totals against that restore. Record the result and keep an
immutable release image tag. Plan how to restore the paired backup if a
database migration cannot be rolled back by switching images alone.
