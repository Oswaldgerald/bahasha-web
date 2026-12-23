import React, { useState } from "react";
import { Check, Plus } from "lucide-react";
import { EDUCATION_LEVELS, VOLUNTEER_AREAS, joinEntries, splitEntries, toggled } from "../../shared/forms/memberOptions";
import { SKILLS } from "./steps";

const OTHER_LIMIT = 120;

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

function Chip({ option, active, onToggle }) {
    const [name, sw] = option;
    const Icon = active ? Check : Plus;
    return <button type="button" className="reg-chip reg-ripple" aria-pressed={active} onClick={() => onToggle(name)}>
        <Icon aria-hidden="true" />
        <span>{name}</span><small lang="sw">{" · "}{sw}</small>
    </button>;
}

function ChipsControl({ state, options, otherLabel, placeholder, initialValue = "" }) {
    const [entries, setEntries] = useState(() => splitEntries(initialValue, options));
    const [changed, setChanged] = useState(false);
    const value = changed ? joinEntries(entries.chosen, entries.other) : initialValue;
    function change(next) {
        setChanged(true);
        setEntries({ ...entries, ...next });
    }
    const { id, name, disabled, ...aria } = state.props;
    return <div className="reg-skills">
        <p className="reg-hint">Tap all that apply, or type your own below. <span lang="sw">Chagua zote zinazohusika.</span></p>
        <input type="hidden" name={name} value={value} disabled={disabled} />
        <div className="reg-chips" role="group" aria-labelledby={id + "-label"}>
            {options.map((option) => <Chip key={option[0]} option={option} active={entries.chosen.includes(option[0])}
                onToggle={(chosen) => change({ chosen: toggled(entries.chosen, chosen) })} />)}
        </div>
        <input id={id} {...aria} disabled={disabled} className="reg-input reg-input-dashed" value={entries.other}
            maxLength={Math.max(OTHER_LIMIT, initialValue.length)} aria-label={otherLabel}
            placeholder={placeholder} onChange={({ target }) => change({ other: target.value })} />
    </div>;
}

export function SkillsControl({ state, initialValue }) {
    return <ChipsControl state={state} initialValue={initialValue} options={SKILLS}
        otherLabel="Other skill / Ujuzi mwingine" placeholder="Other skill, e.g. Carpentry" />;
}

export function VolunteerControl({ state, initialValue }) {
    return <ChipsControl state={state} initialValue={initialValue} options={VOLUNTEER_AREAS}
        otherLabel="Other volunteer area / Eneo lingine" placeholder="Other area, e.g. Decoration" />;
}
