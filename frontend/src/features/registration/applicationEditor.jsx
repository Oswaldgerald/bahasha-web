import React, {useEffect, useLayoutEffect, useRef, useState} from "react";
import {ArrowLeft, ArrowRight, Save} from "lucide-react";
import {ADDRESS_FIELDS, EDUCATION_STEP, RESIDENCE_STEP, STEPS} from "./steps";
import {EducationControl, SkillsControl} from "./educationControls";

const sections = [
    {...STEPS[0], sw: "Personal details"},
    STEPS[EDUCATION_STEP],
    {title: "Residence", sw: "Makazi", fields: [...STEPS[RESIDENCE_STEP].fields, ...ADDRESS_FIELDS]},
];

function ApplicationField({definition, field, messages}) {
    const {name, label, sw, type} = definition;
    const id = `application-${name}`;
    const props = {
        id, name, defaultValue: field.value, required: field.required,
        "aria-invalid": !!messages?.length, "aria-describedby": messages?.length ? id + "-errors" : undefined,
    };
    const Control = type === "education" ? EducationControl : type === "skills" ? SkillsControl : null;
    const Label = Control ? "div" : "label";
    return <div className={`reg-field${definition.wide ? " reg-wide" : ""}`}>
        <Label id={id + "-label"} htmlFor={Control ? undefined : id} className="reg-label">
            <span className="reg-label-main">{label}</span>
            <span className="reg-label-sw" lang="sw">{sw}</span>
        </Label>
        {Control ? <Control state={{id, props: {id, name, "aria-invalid": props["aria-invalid"],
            "aria-describedby": props["aria-describedby"]}}} initialValue={field.value} />
        : field.choices.length
            ? <select {...props} className="reg-input reg-application-select">
                {field.choices.map(([value, caption]) => <option key={value} value={value}>{caption}</option>)}
            </select>
            : type === "textarea"
                ? <textarea {...props} className="reg-input reg-textarea" rows={2} maxLength={field.maxLength ?? undefined} />
                : <input {...props} className="reg-input" maxLength={field.maxLength ?? undefined} placeholder={definition.placeholder} />}
        {messages?.length > 0 && <ul className="reg-errors" id={id + "-errors"}>
            {messages.map(({message}, index) => <li key={index}>{message}</li>)}
        </ul>}
    </div>;
}

export function ApplicationEditor({fields, busy, errors, onSubmit, onCancel}) {
    const [step, setStep] = useState(0);
    const panels = useRef([]);
    const focusTarget = useRef(null);
    const visibleSections = sections.map(section => ({
        ...section, fields: section.fields.filter(({name}) => fields[name]),
    })).filter(section => section.fields.length);
    const last = step === visibleSections.length - 1;

    useEffect(() => {
        const invalid = visibleSections.findIndex(section => section.fields.some(({name}) => errors[name]?.length));
        if (invalid !== -1) navigate(invalid);
    }, [errors, fields]);

    useLayoutEffect(() => {
        if (!focusTarget.current) return;
        const focus = focusTarget.current;
        focusTarget.current = null;
        focus();
    }, [step]);

    function navigate(index, focus) {
        const action = focus ?? (() => {
            const heading = panels.current[index].querySelector("legend");
            heading.focus({preventScroll: true});
            heading.scrollIntoView({block: "nearest"});
        });
        if (index === step) {
            action();
        } else {
            focusTarget.current = action;
            setStep(index);
        }
    }

    function submit(event) {
        event.preventDefault();
        if (busy) return;
        const indices = last ? visibleSections.map((_, index) => index) : [step];
        for (const index of indices) {
            const invalid = Array.from(panels.current[index].elements)
                .find(control => control.willValidate && !control.validity.valid);
            if (invalid) {
                navigate(index, () => invalid.reportValidity());
                return;
            }
        }
        if (last) onSubmit(event);
        else navigate(step + 1);
    }

    return <form id="pending-application-editor" className="reg-application-editor" onSubmit={submit} noValidate>
        <h3>Edit details <small lang="sw">Hariri taarifa</small></h3>
        <ol className="reg-application-progress" aria-label="Application sections" role="list">
            {visibleSections.map((section, index) =>
                <li key={section.title} aria-current={index === step ? "step" : undefined}
                    data-status={index < step ? "done" : undefined}>
                    <span aria-hidden="true">{index + 1}</span>
                    <strong lang={section.titleLang}>{section.title}</strong>
                </li>)}
        </ol>
        {visibleSections.map((section, index) =>
            <fieldset className="reg-application-section" key={section.title} hidden={index !== step}
                disabled={busy} ref={panel => { panels.current[index] = panel; }}>
                <legend tabIndex={-1}><span lang={section.titleLang}>{section.title}</span>
                    <small lang={section.titleLang ? "en" : "sw"}>{section.sw}</small>
                </legend>
                <div className="reg-grid">
                    {section.fields.map(definition => <ApplicationField key={definition.name} definition={definition}
                        field={fields[definition.name]} messages={errors[definition.name]} />)}
                </div>
            </fieldset>)}
        <div className="reg-application-actions">
            <button type="button" className="reg-btn reg-btn-outlined" disabled={busy} onClick={onCancel}>
                <span>Cancel<span className="reg-btn-sw" lang="sw"> · Ghairi</span></span>
            </button>
            {step > 0 && <button type="button" className="reg-btn reg-btn-outlined" disabled={busy}
                onClick={() => navigate(step - 1)}>
                <ArrowLeft aria-hidden="true" /><span>Back<span className="reg-btn-sw" lang="sw"> · Rudi</span></span>
            </button>}
            <button type="submit" className="reg-btn reg-btn-filled" disabled={busy}>
                {last ? <><Save aria-hidden="true" /><span>{busy ? "Saving..." : "Save changes"}
                    <span className="reg-btn-sw" lang="sw"> · Hifadhi</span></span></>
                : <><span>Continue<span className="reg-btn-sw" lang="sw"> · Endelea</span></span>
                    <ArrowRight aria-hidden="true" /></>}
            </button>
        </div>
    </form>;
}
