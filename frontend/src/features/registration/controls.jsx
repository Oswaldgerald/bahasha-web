import React, { useLayoutEffect, useRef, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { isClearable } from "../../shared/forms/memberOptions";
import { DateField } from "../../shared/ui/dateField";

const SEARCH_THRESHOLD = 5;
// Phones capitalise the first letter unless told not to.
const AS_TYPED = new Set(["username", "email"]);
const AUTOCOMPLETE = {
    full_name: "name", email: "email", phone_number: "tel-national", username: "username",
    residence_area: "address-level2", password: "new-password", password_confirmation: "new-password",
};

function SearchSelect({ options, initial, hint, ...props }) {
    const ref = useRef(null);
    useLayoutEffect(() => {
        const select = ref.current;
        if (!window.Choices) return undefined;
        const choices = new window.Choices(select, {
            allowHTML: false, shouldSort: false, itemSelectText: "",
            labelId: select.id + "-label",
            searchEnabled: options.length > SEARCH_THRESHOLD,
            removeItemButton: isClearable(props.required, options),
            searchPlaceholderValue: hint || "Search / Tafuta", noResultsText: "No matches / Hakuna matokeo",
        });
        select.choicesInstance = choices;
        return () => {
            choices.destroy();
            delete select.choicesInstance;
        };
    }, [hint]);
    return <div className="reg-select"><select ref={ref} defaultValue={initial} {...props}>
        {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select></div>;
}

export function SelectControl({ spec, state }) {
    return <SearchSelect {...state.props} options={state.options} hint={spec.searchHint} initial={state.initial} />;
}

export function TextControl({ definition, spec, state }) {
    return <input {...state.props} className="reg-input" type={definition.type} maxLength={spec.maxLength ?? undefined}
        placeholder={definition.placeholder} autoComplete={AUTOCOMPLETE[definition.name]}
        autoCapitalize={AS_TYPED.has(definition.name) ? "none" : undefined} />;
}

export function PasswordControl({ definition, spec, state }) {
    const [visible, setVisible] = useState(false);
    const Icon = visible ? EyeOff : Eye;
    return <div className="reg-password">
        <input {...state.props} className="reg-input" type={visible ? "text" : "password"}
            maxLength={spec.maxLength ?? undefined} autoComplete={AUTOCOMPLETE[definition.name]} />
        <button type="button" className="reg-icon-button reg-ripple" aria-pressed={visible}
            aria-label={visible ? "Hide password" : "Show password"} onClick={() => setVisible(!visible)}>
            <Icon aria-hidden="true" />
        </button>
    </div>;
}

export function TextareaControl({ definition, spec, state }) {
    return <textarea {...state.props} className="reg-input reg-textarea" rows={3}
        maxLength={spec.maxLength ?? undefined} placeholder={definition.placeholder} />;
}

export function DateControl({ definition, state }) {
    return <div className="reg-date"><DateField {...state.props} label={definition.label} pastOnly
        birthDate={state.birthDate} onChange={state.onDate} /></div>;
}

function splitBilingual(text) {
    const [main, sw] = text.split(" / ");
    return { main, sw };
}

export function ClearButton({ visible, onClear }) {
    if (!visible) return null;
    return <button type="button" className="reg-clear" onClick={onClear}>Clear<span lang="sw"> · Futa</span></button>;
}

function Tile({ option, state, first, selected, onSelect }) {
    const [value, text] = option;
    const { main, sw } = splitBilingual(text);
    const { id, ...props } = state.props;
    return <label className="reg-tile reg-ripple">
        <input type="radio" {...props} id={first ? id : undefined} value={value}
            checked={value === selected} onChange={() => onSelect(value)} />
        <span className="reg-tile-text">{main}{sw && <small lang="sw">{sw}</small>}</span>
    </label>;
}

export function TileControl({ state }) {
    const [selected, setSelected] = useState(state.initial ?? "");
    const options = state.options.filter(([value]) => value !== "");
    function clear() {
        setSelected("");
        state.onClear();
    }
    return <>
        <div className="reg-tiles" role="radiogroup" aria-labelledby={state.id + "-label"} data-count={options.length}>
            {options.map((option, index) => <Tile key={option[0]} option={option} state={state} first={index === 0}
                selected={selected} onSelect={setSelected} />)}
        </div>
        <ClearButton visible={Boolean(selected) && !state.props.required} onClear={clear} />
    </>;
}

export function SwitchControl({ definition, state }) {
    return <label className="reg-switch reg-ripple">
        <span className="reg-switch-text">
            <strong>{definition.label}</strong>
            <small lang="sw">{definition.sw}</small>
        </span>
        <input type="checkbox" role="switch" {...state.props} />
        <span className="reg-switch-track" aria-hidden="true" />
    </label>;
}
