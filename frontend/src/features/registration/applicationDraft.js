const DRAFT_KEPT = "Your changes are kept. Verify again to save them. / Mabadiliko yako yamehifadhiwa hapa. Thibitisha tena ili kuyahifadhi.";
const REVERIFY = new Set([403, 409]);

export function needsVerification(response) {
    return REVERIFY.has(response.status);
}

export function draftKeptMessage(error) {
    return `${error} ${DRAFT_KEPT}`;
}

export function draftFrom(body, fields) {
    return Object.fromEntries(Object.keys(fields).map(name => [name, body.get(name) ?? ""]));
}

// A changed membership can allow different fields, so only those still editable are restored.
export function withDraft(fields, draft) {
    return Object.fromEntries(Object.entries(fields).map(([name, field]) =>
        [name, { ...field, value: draft?.[name] ?? field.value }]));
}
