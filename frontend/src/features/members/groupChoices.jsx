import React from "react";
import {toggled} from "../../shared/forms/memberOptions";

const SEPARATOR = " - ";

// The server labels each group as "Type - Name".
function splitLabel(label) {
    const [kind, ...name] = label.split(SEPARATOR);
    return {kind, name: name.join(SEPARATOR)};
}

function GroupChoice({option: [id, label], name, checked, onToggle}) {
    const group = splitLabel(label);
    return <label className="config-checkbox">
        <input type="checkbox" name={name} value={id} checked={checked} onChange={() => onToggle(id)} />
        <span>{group.name} <small className="field-translation">{group.kind}</small></span>
    </label>;
}

export function GroupChoices({id, name, choices, value, onChange, "aria-describedby": describedBy}) {
    if (!choices.length) return <p id={id} className="field-help">This church has no groups yet. <span lang="sw">Hakuna vikundi kwa sasa.</span></p>;
    return <div id={id} className="group-choices" role="group" aria-labelledby={id + "-label"} aria-describedby={describedBy}>
        {choices.map(option => <GroupChoice key={option[0]} option={option} name={name} checked={value.includes(option[0])}
            onToggle={group => onChange(toggled(value, group))} />)}
    </div>;
}
