export const EDUCATION_LEVELS = [
    ["Primary", "Msingi"], ["Secondary", "Sekondari"], ["Certificate", "Cheti"],
    ["Diploma", "Stashahada"], ["Degree", "Shahada"], ["Postgraduate", "Uzamili"],
];

export const VOLUNTEER_AREAS = [
    ["Choir", "Kwaya"], ["Ushering", "Ukaribishaji"], ["Sunday school", "Shule ya Jumapili"],
    ["Prayer team", "Maombi"], ["Media and sound", "Habari na sauti"], ["Cleaning", "Usafi"],
    ["Youth ministry", "Vijana"], ["Visiting the sick", "Kutembelea wagonjwa"],
];

// Education is stored as text, so keep an older free-text answer selectable.
export function educationSpec(spec) {
    const levels = EDUCATION_LEVELS.map(([value, sw]) => [value, `${value} / ${sw}`]);
    const known = !spec.value || EDUCATION_LEVELS.some(([value]) => value === spec.value);
    const saved = known ? [] : [[spec.value, spec.value]];
    return {...spec, kind: "select", choices: [["", "Not specified / Haijabainishwa"], ...levels, ...saved]};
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
