import React, {useEffect, useRef, useState} from "react";
import {ArrowLeft, ArrowRight, Eye, EyeOff, Save, UserRound} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {sections} from "./memberFields";
import {DateField} from "../../shared/ui/dateField";
import {clearChoiceError, focusInvalidChoice} from "../../shared/forms/choiceValidation";
import {educationSpec, isClearable} from "../../shared/forms/memberOptions";
import {AFTER_BIRTH, withoutStaleDateErrors} from "../../shared/forms/memberDates";
import {staffRequest} from "../../shared/api/staffRequest";
import {GroupChoices, KeptGroups, groupsAfterAnswer} from "./groupChoices";
import {checkSections, memberPayload, sectionWithErrors, sendMember} from "./memberSubmission";

const CONDITIONS = {baptism_date: "is_baptized", confirmation_date: "is_confirmed", church_groups: "volunteer_interest"};
const DETAIL_FOR = Object.fromEntries(Object.entries(CONDITIONS).map(([detail, answer]) => [answer, detail]));
const WIDE_KINDS = new Set(["multiple", "textarea"]);
const CHURCH_CHOICES = new Set(["jumuiya", "church_groups"]);

export function Errors({messages, id}) {
    return messages?.length > 0 && <ul className="errorlist" id={id}>{messages.map((message, i) => <li key={i}>{message}</li>)}</ul>;
}

function Choice({spec, value, onChange, ...props}) {
    const ref = useRef(null);
    const initialValue = useRef(value);
    useEffect(() => {
        const select = ref.current;
        if (!window.Choices || spec.disabled) return;
        const widget = new window.Choices(select, {
            allowHTML: false, shouldSort: false, searchEnabled: spec.choices.length > 5,
            removeItemButton: isClearable(spec.required, spec.choices),
            itemSelectText: "", searchPlaceholderValue: "Search / Tafuta", noResultsText: "No matches / Hakuna matokeo",
            labelId: props.id + "-label",
        });
        return () => widget.destroy();
    }, []);
    return <select ref={ref} {...props} defaultValue={initialValue.current}
        onInvalid={focusInvalidChoice} onChange={event => {
            clearChoiceError(event);
            onChange(event.target.value);
        }}>
        {spec.choices.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select>;
}

function Field({definition: [name, label, sw], spec, value, messages, birthDate, onChange}) {
    const [show, setShow] = useState(false);
    const id = "member-" + name;
    const props = {id, name, required: spec.required, disabled: spec.disabled,
        "aria-invalid": messages ? true : undefined, "aria-describedby": messages ? id + "-errors" : undefined};
    if (name === "church" && spec.disabled && value && !messages) return null;
    return <div className={`form-field${WIDE_KINDS.has(spec.kind) ? " form-field-wide" : ""}`}>
        {spec.kind === "checkbox" ? <label className="checkbox-field">
            <input {...props} type="checkbox" checked={value} onChange={event => onChange(event.target.checked)} />
            <span>{label} <small className="field-translation" lang="sw">{sw}</small></span>
        </label> : <>
            <label id={id + "-label"} htmlFor={id}>{label} <small className="field-translation" lang="sw">{sw}</small></label>
            {spec.kind === "select" ? <Choice {...props} spec={spec} value={value} onChange={onChange} />
                : spec.kind === "multiple" ? <GroupChoices {...props} choices={spec.choices} value={value} onChange={onChange} />
                : spec.kind === "textarea" ? <textarea {...props} rows={3} maxLength={spec.max_length ?? undefined} value={value} onChange={event => onChange(event.target.value)} />
                : spec.kind === "date" ? <DateField {...props} label={label} value={value ?? ""} onChange={onChange} pastOnly birthDate={birthDate} />
                : <div className={spec.kind === "password" ? "member-password" : undefined}>
                    <input {...props} type={name === "phone_number" ? "tel" : show ? "text" : spec.kind} value={value}
                        maxLength={spec.max_length ?? undefined}
                        autoComplete={spec.kind === "password" ? "new-password" : undefined}
                        onChange={event => onChange(event.target.value)} />
                    {spec.kind === "password" && <button type="button" className="icon-action" title={show ? "Hide password" : "Show password"}
                        aria-label={show ? "Hide password" : "Show password"} onClick={() => setShow(!show)}>
                        {show ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
                    </button>}
                </div>}
        </>}
        <Errors messages={messages} id={id + "-errors"} />
    </div>;
}

function sectionFromHash() {
    return Math.max(0, sections.findIndex(([id]) => "#" + id === window.location.hash));
}

export function MemberEditor({config, url, submitUrl, edit}) {
    const [fields, setFields] = useState(config.fields);
    const [values, setValues] = useState(() => Object.fromEntries(Object.entries(fields).map(([name, spec]) => [name, spec.value])));
    const [step, setStep] = useState(sectionFromHash);
    const [errors, setErrors] = useState({});
    const [photo, setPhoto] = useState(null);
    const [preview, setPreview] = useState(null);
    const [busy, setBusy] = useState(false);
    const [optionsBusy, setOptionsBusy] = useState(false);
    const [optionError, setOptionError] = useState("");
    const [revision, setRevision] = useState(0);
    const heading = useRef(null);
    const form = useRef(null);
    const blocked = busy || optionsBusy || Boolean(optionError);
    const [section, title, sw, definitions] = sections[step];
    useEffect(() => {
        if (!photo) {setPreview(null); return;}
        const objectUrl = URL.createObjectURL(photo);
        setPreview(objectUrl);
        return () => URL.revokeObjectURL(objectUrl);
    }, [photo]);

    function go(index) {
        setStep(index);
        window.history.replaceState(null, "", "#" + sections[index][0]);
        requestAnimationFrame(() => heading.current?.focus());
    }

    function update(name, value) {
        setValues(previous => {
            const next = {...previous, [name]: value};
            if (name === "church") Object.assign(next, {jumuiya: "", church_groups: []});
            if (name === "volunteer_interest") next.church_groups = groupsAfterAnswer(value, fields, previous);
            else if (value !== "true" && DETAIL_FOR[name]) next[DETAIL_FOR[name]] = "";
            return next;
        });
        setErrors(previous => withoutStaleDateErrors(previous, name));
        if (name === "church") loadOptions(value);
    }

    async function loadOptions(church) {
        setOptionsBusy(true);
        setOptionError("");
        try {
            const updated = await staffRequest(url + "?" + new URLSearchParams({church}));
            setFields(updated.fields);
            setRevision(value => value + 1);
        } catch (error) {
            setOptionError(error.message);
        } finally {
            setOptionsBusy(false);
        }
    }

    function showErrors(messages) {
        setErrors(messages);
        const target = sectionWithErrors(messages);
        if (target >= 0) go(target);
    }

    async function attempt(action) {
        setBusy(true);
        setErrors({});
        try {
            await action();
        } catch (error) {
            showErrors(error.result?.errors ?? {__all__: [error.message]});
        } finally {
            setBusy(false);
        }
    }

    // Going back is always allowed; going forward needs the earlier sections to be valid.
    function open(target) {
        if (target <= step) {go(target); return;}
        if (blocked || !form.current.reportValidity()) return;
        attempt(async () => {
            const messages = await checkSections({url: config.check_url, fields, values, photo, end: target});
            if (Object.keys(messages).length) showErrors(messages);
            else go(target);
        });
    }

    function submit(event) {
        event.preventDefault();
        if (blocked) return;
        if (step < sections.length - 1) {open(step + 1); return;}
        attempt(async () => {
            const result = await sendMember(submitUrl, memberPayload(fields, values, photo));
            window.location.assign(result.redirect);
        });
    }

    const image = preview || (!values.remove_picture && config.picture_url);
    return <form className="member-form" ref={form} onSubmit={submit}>
        <h1 className="staff-member-title">{edit ? `Edit ${config.name}` : "Add Member"} <small lang="sw">{edit ? "Hariri msharika" : "Ongeza msharika"}</small></h1>
        <nav className="member-form-steps" aria-label="Member form sections">
            {sections.map(([id, label], index) => <button key={id} className="btn-secondary" type="button"
                aria-current={step === index ? "step" : undefined} onClick={() => open(index)}>{index + 1}. {label}</button>)}
        </nav>
        <section className="card member-form-section" id={section} aria-labelledby="member-step">
            <div className="member-section-heading"><div>
                <h2 id="member-step" ref={heading} tabIndex={-1}>{title}</h2><p lang="sw">{sw}</p>
            </div><small>{step + 1} / {sections.length}</small></div>
            <div role="alert"><Errors messages={errors.__all__} /></div>
            {step === 0 && <div className="member-photo-editor">
                <div className="member-photo-preview">{image ? <img src={image} alt="Member photo preview" /> : <UserRound aria-hidden="true" />}</div>
                <div className="member-photo-controls">
                    <label htmlFor="member-photo">Member photo <small lang="sw">Picha ya msharika</small></label>
                    <input key={step} id="member-photo" type="file" accept="image/jpeg,image/png,image/webp"
                        onChange={event => setPhoto(event.target.files[0] ?? null)} />
                    <small>JPEG, PNG, or WebP, up to 5 MB.</small>
                    {photo && <button type="button" className="btn-secondary" onClick={() => {
                        document.getElementById("member-photo").value = "";
                        setPhoto(null);
                    }}>Clear {photo.name}</button>}
                    {config.picture_url && <label className="member-remove-photo"><input type="checkbox"
                        checked={values.remove_picture} onChange={event => update("remove_picture", event.target.checked)} /> Remove current photo</label>}
                    <Errors messages={errors.profile_picture} />
                </div>
            </div>}
            {optionError && <div role="alert">{optionError} <button type="button" className="btn-secondary" onClick={() => loadOptions(values.church)}>Retry</button></div>}
            <fieldset className="member-editor-fields" disabled={busy || optionsBusy}>
                <div className="form-grid member-form-grid">
                    {definitions.map(definition => {
                        const [name] = definition;
                        const status = CONDITIONS[name];
                        const spec = name === "education" ? educationSpec(fields[name]) : fields[name];
                        if (!fields[name] || (status && values[status] !== "true" && !errors[name])) return null;
                        const dependent = CHURCH_CHOICES.has(name);
                        return <Field key={dependent ? name + revision : name} definition={definition} spec={spec}
                            value={values[name]} messages={errors[name]}
                            birthDate={AFTER_BIRTH.has(name) ? values.date_of_birth : undefined} onChange={value => update(name, value)} />;
                    })}
                </div>
            </fieldset>
            {step === 1 && values.volunteer_interest !== "true" && <KeptGroups choices={fields.church_groups.choices} value={values.church_groups} />}
            {step === 1 && <a href={config.groups_url}>Manage church groups <span lang="sw">· Simamia vikundi</span></a>}
        </section>
        <div className="member-form-actions">
            <a className="btn-secondary" href={config.cancel_url}>Cancel · Ghairi</a>
            {step > 0 && <button className="btn-secondary" type="button" onClick={() => go(step - 1)}><ArrowLeft aria-hidden="true" /> Back · Rudi</button>}
            <button className="btn-primary" type="submit" disabled={blocked}>
                {step === sections.length - 1 ? <><BusyIcon busy={busy} icon={Save} /> {busy ? "Saving…" : "Save Member · Hifadhi msharika"}</>
                    : <>{busy ? "Checking…" : "Continue · Endelea"} <ArrowRight aria-hidden="true" /></>}
            </button>
        </div>
    </form>;
}
