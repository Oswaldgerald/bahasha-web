import React, { useState } from "react";
import { Check, Plus } from "lucide-react";
import { toggled } from "../../shared/forms/memberOptions";

function GroupChip({ group, active, disabled, onToggle }) {
    const [id, name] = group;
    const Icon = active ? Check : Plus;
    return <button type="button" className="reg-chip reg-ripple" aria-pressed={active} disabled={disabled}
        onClick={() => onToggle(id)}>
        <Icon aria-hidden="true" /><span>{name}</span>
    </button>;
}

export function VolunteerControl({ state }) {
    const [chosen, setChosen] = useState([]);
    const { id, name, disabled } = state.props;
    if (!state.options.length) {
        return <p className="reg-hint">This church has no groups to choose from yet. <span lang="sw">Hakuna vikundi kwa sasa.</span></p>;
    }
    return <div className="reg-skills">
        <p className="reg-hint">Tap all that apply. <span lang="sw">Chagua vyote vinavyohusika.</span></p>
        {chosen.map((group) => <input key={group} type="hidden" name={name} value={group} disabled={disabled} />)}
        <div className="reg-chips" role="group" aria-labelledby={id + "-label"}>
            {state.options.map((group) => <GroupChip key={group[0]} group={group} disabled={disabled}
                active={chosen.includes(group[0])} onToggle={(value) => setChosen((list) => toggled(list, value))} />)}
        </div>
    </div>;
}
