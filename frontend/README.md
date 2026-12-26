# Bahasha React frontend

Django serves each React screen through a template and keeps ownership of
routing, authentication, validation, and data. React renders the interface
and calls the same-origin Django APIs.

| Folder | Responsibility |
| --- | --- |
| `src/features/` | Screens and code specific to each feature: registration, public auth, dashboard, members, church configuration, accounts, finance setup, contributions, and reporting (including notifications and audit). |
| `src/layouts/` | Staff shell, navigation, and account menu. |
| `src/shared/ui/` | Reusable components, such as the date picker and loader. |
| `src/shared/forms/` | Form helpers shared by multiple features. |
| `src/shared/api/` | Shared staff request and CSRF helpers. |

Add feature-specific code beside its screen. Move it to `shared/` only
when it serves more than one feature. Styles and Django templates remain in
`../static/css/` and `../templates/`.

From the repository root:

```sh
npm --prefix frontend ci
npm --prefix frontend run build
```

`build.mjs` maps each mounted screen to its public bundle name in
`dist/frontend/`. Keep those names stable when moving source files: Django
templates load them by name. The Docker build and GitHub Actions use the
same build command. See [the React migration guide](../docs/WEB_REACT_MIGRATION.md)
for the Django API boundaries.
