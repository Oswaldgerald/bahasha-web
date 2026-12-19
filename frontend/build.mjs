import { build } from "esbuild";

// Django templates load these filenames from the frontend static directory.
const entryPoints = {
    registration: "src/features/registration/registration.jsx",
    login: "src/features/public-auth/login.jsx",
    recovery: "src/features/public-auth/recovery.jsx",
    dashboard: "src/features/dashboard/dashboard.jsx",
    members: "src/features/members/members.jsx",
    memberScreen: "src/features/members/memberScreen.jsx",
    configuration: "src/features/church-configuration/configuration.jsx",
    accounts: "src/features/accounts/accounts.jsx",
    finance: "src/features/finance-setup/finance.jsx",
    contributionScreen: "src/features/contributions/contributionScreen.jsx",
    reporting: "src/features/reporting/reporting.jsx",
};

await build({
    entryPoints,
    bundle: true,
    minify: true,
    define: { "process.env.NODE_ENV": '"production"' },
    outdir: "dist/frontend",
});
