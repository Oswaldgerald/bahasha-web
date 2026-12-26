import React from "react";
import {
    DateControl, PasswordControl, SelectControl, SwitchControl, TextControl, TextareaControl, TileControl,
} from "./controls";
import { AFTER_BIRTH } from "../../shared/forms/memberDates";
import { EducationControl, SkillsControl } from "./educationControls";
import { FileControl } from "./photoControl";
import { GroupsControl } from "./groupsControl";

const SEARCHABLE = new Set(["church", "jumuiya", "phone_country_code"]);
const CHURCH_CHOICES = new Set(["jumuiya", "church_groups"]);
const TILE_LIMIT = 5;
const CONTROLS = {
    text: TextControl, tel: TextControl, email: TextControl, password: PasswordControl,
    textarea: TextareaControl, date: DateControl, file: FileControl, checkbox: SwitchControl,
    select: SelectControl, tiles: TileControl, education: EducationControl, skills: SkillsControl,
    groups: GroupsControl,
};
const GROUP_KINDS = new Set(["tiles", "education", "skills", "groups"]);

function jumuiyaPlaceholder(church, communities) {
    if (!church) return "Choose a church first / Chagua kanisa kwanza";
    return communities.length ? "Choose Jumuiya / Chagua jumuiya" : "No Jumuiya available / Hakuna jumuiya";
}

function choiceOptions(name, { config, church }) {
    if (name === "church_groups") return config.groups?.[church] ?? [];
    if (name !== "jumuiya") return config.choices[name];
    const communities = config.communities?.[church] ?? [];
    return [["", jumuiyaPlaceholder(church, communities)], ...communities];
}

function controlKind(definition, options) {
    if (!options || definition.type === "groups") return definition.type;
    const real = options.filter(([value]) => value !== "");
    return SEARCHABLE.has(definition.name) || real.length > TILE_LIMIT ? "select" : "tiles";
}

function isHidden({ condition }, answers) {
    return Boolean(condition && answers[condition] !== "true");
}

function initialChoice(name, options, config) {
    return name === "phone_country_code" ? config.countryCode : options?.[0]?.[0];
}

function ariaProps(id, messages) {
    if (!messages.length) return {};
    return { "aria-invalid": true, "aria-describedby": id + "-errors" };
}

function fieldState(definition, spec, context) {
    const { name } = definition;
    const messages = context.errors[name] || [];
    const hidden = isHidden(definition, context.answers);
    const options = choiceOptions(name, context);
    const id = "id_" + name;
    const emptyJumuiya = name === "jumuiya" && options.length < 2;
    return {
        id, messages, hidden, options, onClear: () => context.answer(name, ""), kind: controlKind(definition, options),
        birthDate: AFTER_BIRTH.has(name) ? context.answers.date_of_birth : undefined,
        onDate: (value) => context.changeDate(name, value),
        initial: initialChoice(name, options, context.config),
        props: { id, name, required: spec.required, disabled: hidden || emptyJumuiya, ...ariaProps(id, messages) },
    };
}

function labelTag(kind) {
    return GROUP_KINDS.has(kind) ? "p" : "label";
}

function FieldLabel({ definition, state, showOptional }) {
    if (state.kind === "checkbox") return null;
    const Tag = labelTag(state.kind);
    const target = Tag === "label" ? { htmlFor: state.id } : {};
    return <Tag id={state.id + "-label"} className="reg-label" {...target}>
        <span className="reg-label-main">{definition.label}</span>
        <span className="reg-label-sw" lang="sw">{" · "}{definition.sw}</span>
        {showOptional && <span className="reg-optional">Optional</span>}
    </Tag>;
}

function FieldErrors({ id, messages }) {
    if (!messages.length) return null;
    return <ul id={id + "-errors"} className="reg-errors">
        {messages.map(({ message }) => <li key={message}>{message}</li>)}
    </ul>;
}

function fieldClass(definition) {
    return "reg-field" + (definition.wide ? " reg-wide" : "");
}

export function Field({ definition, context, order }) {
    const spec = context.config.fields[definition.name];
    if (!spec) return null;
    const state = fieldState(definition, spec, context);
    const Control = CONTROLS[state.kind];
    const controlKey = CHURCH_CHOICES.has(definition.name) ? context.church : definition.name;
    return <div className={fieldClass(definition)} hidden={state.hidden} style={{ "--i": order }}>
        <FieldLabel definition={definition} state={state} showOptional={!spec.required && !context.optionalStep} />
        <Control key={controlKey} definition={definition} spec={spec} state={state} />
        <FieldErrors id={state.id} messages={state.messages} />
    </div>;
}
