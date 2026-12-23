export const AFTER_BIRTH = new Set(["baptism_date", "confirmation_date"]);

// Changing one of these answers makes the server messages on the listed dates out of date.
const RECHECKED = {
    date_of_birth: ["date_of_birth", ...AFTER_BIRTH],
    baptism_date: ["baptism_date"], is_baptized: ["baptism_date"],
    confirmation_date: ["confirmation_date"], is_confirmed: ["confirmation_date"],
};

export function withoutStaleDateErrors(errors, changed) {
    const stale = RECHECKED[changed];
    if (!stale) return errors;
    return Object.fromEntries(Object.entries(errors).filter(([name]) => !stale.includes(name)));
}
