export const EDUCATION_LEVELS = [
    ["Primary", "Msingi"], ["Secondary", "Sekondari"], ["Certificate", "Cheti"],
    ["Diploma", "Stashahada"], ["Degree", "Shahada"], ["Postgraduate", "Uzamili"],
];

// Education is stored as text, so keep an older free-text answer selectable.
export function educationSpec(spec) {
    const levels = EDUCATION_LEVELS.map(([value, sw]) => [value, `${value} / ${sw}`]);
    const known = !spec.value || EDUCATION_LEVELS.some(([value]) => value === spec.value);
    const saved = known ? [] : [[spec.value, spec.value]];
    return {...spec, kind: "select", choices: [["", "Select education / Chagua elimu"], ...levels, ...saved]};
}

// Only an optional list with an empty choice can be cleared.
export function isClearable(required, choices) {
    return !required && choices.some(([value]) => value === "");
}

export function splitEntries(text, options) {
    const entries = text.split(",").map(entry => entry.trim()).filter(Boolean);
    const known = new Set(options.map(([value]) => value));
    return {
        chosen: entries.filter(entry => known.has(entry)),
        other: entries.filter(entry => !known.has(entry)).join(", "),
    };
}

export function joinEntries(chosen, other) {
    return [...chosen, other.trim()].filter(Boolean).join(", ");
}

export function toggled(list, name) {
    return list.includes(name) ? list.filter(item => item !== name) : [...list, name];
}
