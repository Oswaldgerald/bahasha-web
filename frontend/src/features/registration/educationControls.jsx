import React, { useState } from "react";
import { Check, Plus } from "lucide-react";
import { EDUCATION_LEVELS, SKILLS } from "./steps";

const OTHER_SKILL_LIMIT = 120;

function EducationTile({ level, state, selected, onSelect, first }) {
    const [value, sw] = level;
    const { id, ...props } = state.props;
    function clearIfSelected() {
        if (selected === value) onSelect("");
    }
    return <label className="reg-tile reg-ripple">
        <input type="radio" {...props} id={first ? id : undefined} value={value} checked={selected === value}
            onChange={() => onSelect(value)} onClick={clearIfSelected} />
        <span className="reg-tile-text">{value}<small lang="sw">{sw}</small></span>
    </label>;
}

export function EducationControl({ state, initialValue = "" }) {
    const [selected, setSelected] = useState(initialValue);
    const levels = initialValue && !EDUCATION_LEVELS.some(([value]) => value === initialValue)
        ? [...EDUCATION_LEVELS, [initialValue, "Iliyohifadhiwa"]] : EDUCATION_LEVELS;
    return <div className="reg-tiles" role="radiogroup" aria-labelledby={state.id + "-label"} data-count={levels.length}>
        {levels.map((level, index) => <EducationTile key={level[0]} level={level} state={state}
            selected={selected} onSelect={setSelected} first={index === 0} />)}
    </div>;
}

function SkillChip({ skill, active, onToggle }) {
    const [name, sw] = skill;
    const Icon = active ? Check : Plus;
    return <button type="button" className="reg-chip reg-ripple" aria-pressed={active} onClick={() => onToggle(name)}>
        <Icon aria-hidden="true" />
        <span>{name}</span><small lang="sw">{" · "}{sw}</small>
    </button>;
}

function toggled(list, name) {
    return list.includes(name) ? list.filter((item) => item !== name) : [...list, name];
}

export function SkillsControl({ state, initialValue = "" }) {
    const entries = initialValue.split(",").map(value => value.trim()).filter(Boolean);
    const known = name => SKILLS.some(([value]) => value === name);
    const [chosen, setChosen] = useState(() => entries.filter(known));
    const [other, setOther] = useState(() => entries.filter(name => !known(name)).join(", "));
    const [changed, setChanged] = useState(false);
    const value = changed ? [...chosen, other.trim()].filter(Boolean).join(", ") : initialValue;
    const { id, name, disabled, ...aria } = state.props;
    return <div className="reg-skills">
        <p className="reg-hint">Tap all that apply, or type your own below. <span lang="sw">Chagua zote zinazohusika.</span></p>
        <input type="hidden" name={name} value={value} />
        <div className="reg-chips" role="group" aria-labelledby={id + "-label"}>
            {SKILLS.map((skill) => <SkillChip key={skill[0]} skill={skill} active={chosen.includes(skill[0])}
                onToggle={(skillName) => { setChanged(true); setChosen((list) => toggled(list, skillName)); }} />)}
        </div>
        <input id={id} {...aria} disabled={disabled} className="reg-input reg-input-dashed" value={other}
            maxLength={Math.max(OTHER_SKILL_LIMIT, initialValue.length)} aria-label="Other skill / Ujuzi mwingine"
            placeholder="Other skill, e.g. Carpentry" onChange={({ target }) => { setChanged(true); setOther(target.value); }} />
    </div>;
}
