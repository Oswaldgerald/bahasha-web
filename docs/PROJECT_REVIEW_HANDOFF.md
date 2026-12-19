# Bahasha project review handoff

## Starting point

- Repository: `Oswaldgerald/bahasha-web`. Work on `develop`; do not merge
  to `main` or deploy without approval. Do not force-push.
- Run `git status --short --branch` and check the branch tips before changing
  anything.

## Completed on 19 December 2026

- [x] **P1: Dashboard reporting period.** Financial figures (totals, transaction
  count, completion, and category table) cover each church's active year. If a
  church has several active years, the latest is used. The all-churches
  workspace combines each church's own active year, names the years, and counts
  active churches that are left out because they have none. Member counts and
  recent activity stay workspace-wide, and recent contributions are labelled
  "All years".
- [x] **P1: Opening contributions.** Openings are a separate `opening_amount` on
  the annual target, not ledger entries. The contributed total is always opening
  plus posted contributions. Member details, the statement, the summary report,
  and the dashboard include openings. The weekly report covers postings only, and
  the mobile category totals still count postings only. No historical amounts were
  migrated; `audit_opening_balances` lists rows to review (see
  [PUBLIC_LAUNCH.md](PUBLIC_LAUNCH.md)).
- [x] **P2: React checks in GitHub Actions.** The `frontend` job does a locked
  install, builds the screens, and runs the Chromium smoke tests in
  `browser_tests/` with synthetic data.

## Still open

- [ ] **Release gate: Verify staging before going public.** Follow
  [PUBLIC_LAUNCH.md](PUBLIC_LAUNCH.md) and [LAUNCH_HANDOFF.md](LAUNCH_HANDOFF.md).
  Verify HTTPS, SMTP delivery and recovery/invitation links, registration
  approval, CSV import, Excel posting, and an isolated database/media
  restore. Keep `PAYMENTS_ENABLED=False`. Treat live mobile payments as
  a separate rollout; see [PAYMENT_PROVIDERS.md](PAYMENT_PROVIDERS.md).

## Verification commands

```sh
git diff --check
npm --prefix frontend ci
npm --prefix frontend run build
make test
python manage.py test browser_tests --pattern "browser_*.py"
docker compose exec -T web python manage.py makemigrations --check --dry-run
```

The browser tests need a built frontend, PostgreSQL, and
`requirements-browser.txt`. Set `BROWSER_CHANNEL=chrome` to use an installed Chrome.

Leave unrelated edits alone. Record which checks ran, which issues remain,
and whether the changes were committed or pushed.
