import React from "react";
import {toggled} from "../../shared/forms/memberOptions";

function GroupChoice({option: [id, label], name, checked, onToggle}) {
    return <label className="config-checkbox">
        <input type="checkbox" name={name} value={id} checked={checked} onChange={() => onToggle(id)} />
        <span>{label}</span>
    </label>;
}

// Groups saved before the member answered Yes stay on the record until staff change them.
export function groupsAfterAnswer(answer, fields, values) {
    const saved = values.church === fields.church.value ? fields.church_groups.value : [];
    if (answer === "true") return values.church_groups.length ? values.church_groups : saved;
    return fields.volunteer_interest.value === "true" ? [] : saved;
}

export function KeptGroups({choices, value}) {
    if (!value.length) return null;
    const names = choices.filter(([id]) => value.includes(id)).map(([, label]) => label);
    return <p className="field-help" role="status">This member stays in {names.join(", ")}. Answer Yes to volunteering to change their groups.</p>;
}

export function GroupChoices({id, name, choices, value, onChange, "aria-describedby": describedBy}) {
    if (!choices.length) return <p id={id} className="field-help">This church has no groups yet. <span lang="sw">Hakuna vikundi kwa sasa.</span></p>;
    return <div id={id} className="group-choices" role="group" aria-labelledby={id + "-label"} aria-describedby={describedBy}>
        {choices.map(option => <GroupChoice key={option[0]} option={option} name={name} checked={value.includes(option[0])}
            onToggle={group => onChange(toggled(value, group))} />)}
    </div>;
}
