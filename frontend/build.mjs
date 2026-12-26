import { build } from "esbuild";

// Public screens and the staff workspace have separate entry points.
const entryPoints = {
    registration: "src/features/registration/registration.jsx",
    login: "src/features/public-auth/login.jsx",
    recovery: "src/features/public-auth/recovery.jsx",
    staff: "src/layouts/staff.jsx",
};

await build({
    entryPoints,
    bundle: true,
    minify: true,
    define: { "process.env.NODE_ENV": '"production"' },
    outdir: "dist/frontend",
});
