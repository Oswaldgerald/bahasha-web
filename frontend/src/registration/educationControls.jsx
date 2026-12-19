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

export function EducationControl({ state }) {
    const [selected, setSelected] = useState("");
    return <div className="reg-tiles" role="radiogroup" aria-labelledby={state.id + "-label"} data-count={EDUCATION_LEVELS.length}>
        {EDUCATION_LEVELS.map((level, index) => <EducationTile key={level[0]} level={level} state={state}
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

export function SkillsControl({ state }) {
    const [chosen, setChosen] = useState([]);
    const [other, setOther] = useState("");
    const value = [...chosen, other.trim()].filter(Boolean).join(", ");
    const { id, name, disabled, ...aria } = state.props;
    return <div className="reg-skills">
        <p className="reg-hint">Tap all that apply, or type your own below. <span lang="sw">Chagua zote zinazohusika.</span></p>
        <input type="hidden" name={name} value={value} />
        <div className="reg-chips" role="group" aria-labelledby={id + "-label"}>
            {SKILLS.map((skill) => <SkillChip key={skill[0]} skill={skill} active={chosen.includes(skill[0])}
                onToggle={(skillName) => setChosen((list) => toggled(list, skillName))} />)}
        </div>
        <input id={id} {...aria} disabled={disabled} className="reg-input reg-input-dashed" value={other}
            maxLength={OTHER_SKILL_LIMIT} aria-label="Other skill / Ujuzi mwingine"
            placeholder="Other skill, e.g. Carpentry" onChange={({ target }) => setOther(target.value)} />
    </div>;
}
