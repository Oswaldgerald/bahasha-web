import React, {useEffect, useRef, useState} from "react";
import {Eye, EyeOff, KeyRound, Save, UserRound} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";
import {isClearable} from "../../shared/forms/memberOptions";

const labels = {
    full_name: ["Full name", "Jina kamili"], username: ["Username", "Jina la mtumiaji"],
    email: ["Email address", "Barua pepe"], phone_country_code: ["Country code", "Msimbo wa nchi"],
    phone_number: ["Phone number", "Namba ya simu"], church: ["Church", "Kanisa"],
    role: ["System roles", "Majukumu ya mfumo"], is_active: ["Allow this user to sign in", "Ruhusu kuingia"],
    password1: ["Password", "Nenosiri"], password2: ["Confirm password", "Thibitisha nenosiri"],
    current_password: ["Current password (only to change your email)", "Nenosiri la sasa (kubadili barua pepe tu)"],
    old_password: ["Current password", "Nenosiri la sasa"], new_password1: ["New password", "Nenosiri jipya"],
    new_password2: ["Confirm new password", "Thibitisha nenosiri jipya"],
    education: ["Education", "Elimu"], occupation: ["Occupation", "Kazi au shughuli"],
    workplace: ["Workplace", "Mahali pa kazi"], professional_skills: ["Skills or profession", "Ujuzi au fani"],
    residence_area: ["Area", "Eneo"], residence_neighborhood: ["Neighborhood", "Mtaa"],
    residence_street: ["Street", "Barabara"], residence_house_number: ["House number", "Namba ya nyumba"],
    residence_directions: ["Directions", "Maelekezo ya kufika"],
};

const CURRENT_PASSWORDS = new Set(["old_password", "current_password"]);

function ChoicesField({spec, ...props}) {
    const ref = useRef(null);
    useEffect(() => {
        if (!window.Choices || spec.disabled) return;
        const control = new window.Choices(ref.current, {allowHTML: false, shouldSort: false,
            removeItemButton: spec.kind === "multiple" || isClearable(spec.required, spec.choices), itemSelectText: "",
            searchPlaceholderValue: "Search / Tafuta", labelId: props.id + "-label"});
        return () => control.destroy();
    }, [props.id, spec.disabled, spec.kind]);
    return <select ref={ref} {...props} multiple={spec.kind === "multiple"} defaultValue={spec.value}>
        {spec.choices.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
    </select>;
}

export function Issues({values, id}) {
    return values?.length ? <ul className="errorlist" id={id}>{values.map((value, i) => <li key={i}>{value}</li>)}</ul> : null;
}

export function Field({name, spec, errors}) {
    const [visible, setVisible] = useState(false);
    const id = "account-" + name;
    const [label, sw] = labels[name];
    const caption = <>{label} <small className="field-translation" lang="sw">{sw}</small></>;
    const props = {id, name, disabled: spec.disabled, required: spec.required,
        "aria-invalid": Boolean(errors), "aria-describedby": errors ? id + "-errors" : undefined};
    return <div className={`form-field${name === "role" ? " form-field-wide" : ""}`}>
        {spec.kind === "checkbox" ? <label className="config-checkbox"><input {...props} type="checkbox" defaultChecked={spec.value} /> {caption}</label> : <>
            <label id={id + "-label"} htmlFor={id}>{caption}</label>
            {spec.kind === "select" && spec.disabled
                ? <input id={id} readOnly value={spec.choices.find(([key]) => key === spec.value)?.[1] ?? "Not assigned"} />
                : ["multiple", "select"].includes(spec.kind) ? <ChoicesField {...props} spec={spec} />
                : <div className={spec.kind === "password" ? "member-password" : undefined}>
                    <input {...props} type={visible ? "text" : name === "phone_number" ? "tel" : spec.kind}
        defaultValue={spec.value} maxLength={spec.max_length ?? undefined}
                        autoComplete={CURRENT_PASSWORDS.has(name) ? "current-password" : spec.kind === "password" ? "new-password" : undefined} />
                    {spec.kind === "password" && <button type="button" className="icon-action"
                        title={visible ? "Hide password" : "Show password"} aria-label={visible ? "Hide password" : "Show password"}
                        onClick={() => setVisible(!visible)}>{visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}</button>}
                </div>}
        </>}
        <Issues values={errors} id={id + "-errors"} />
    </div>;
}

export function AccountEditor({data, submitUrl, mode, title, refresh, details}) {
    const profile = mode === "profile";
    const password = mode === "password";
    const [busy, setBusy] = useState(false);
    const [errors, setErrors] = useState({});
    const [notice, setNotice] = useState("");
    const [preview, setPreview] = useState("");
    const [removed, setRemoved] = useState(false);
    const photoInput = useRef(null);
    const summary = useRef(null);
    useEffect(() => () => {if (preview) URL.revokeObjectURL(preview);}, [preview]);

    async function save(event) {
        event.preventDefault();
        if (busy) return;
        const element = event.currentTarget;
        const form = new FormData(element);
        const headers = {"X-CSRFToken": csrfToken()};
        let body = form;
        if (!profile) {
            headers["Content-Type"] = "application/json";
            body = JSON.stringify(Object.fromEntries(Object.entries(data.fields).filter(([, spec]) => !spec.disabled)
                .map(([name, spec]) => [name, spec.kind === "multiple" ? form.getAll(name)
                    : spec.kind === "checkbox" ? form.has(name)
                    : name === "church" ? (form.get(name) ? Number(form.get(name)) : null) : form.get(name)])));
        }
        setBusy(true);
        setErrors({});
        setNotice("");
        try {
            const result = await staffRequest(submitUrl, {method: "POST", headers, body});
            if (profile) {
                if (photoInput.current) photoInput.current.value = "";
                setPreview("");
                setRemoved(false);
                if (element.elements.current_password) element.elements.current_password.value = "";
                setNotice("Profile saved.");
                await refresh();
            } else {
                window.location.assign(result.redirect);
            }
        } catch (error) {
            setErrors(error.result?.errors ?? {__all__: [error.message]});
            requestAnimationFrame(() => summary.current?.focus());
        } finally {setBusy(false);}
    }

    const form = <form className="standard-form" onSubmit={save} encType={profile ? "multipart/form-data" : undefined}>
        {notice && <div className="flash-message success" role="status">{notice}</div>}
        {Object.keys(errors).length > 0 && <div className="config-error" tabIndex={-1} ref={summary} role="alert">
            {errors.__all__ ? <Issues values={errors.__all__} /> : "Review the fields marked below."}
        </div>}
        {profile && <div className="profile-photo-editor">
            <div className="profile-photo-preview">
                {preview || (!removed && data.picture_url) ? <img src={preview || data.picture_url} alt="Profile picture preview" /> : <UserRound aria-hidden="true" />}
            </div>
            <div className="profile-photo-controls">
                <label htmlFor="profile-photo">Profile Picture <small lang="sw" className="field-translation">Picha ya wasifu</small></label>
                <input id="profile-photo" ref={photoInput} name="profile_picture" type="file"
                    accept="image/jpeg,image/png,image/webp" onChange={event => {
                        const file = event.target.files[0];
                        setPreview(file ? URL.createObjectURL(file) : "");
                        if (file) setRemoved(false);
                    }} />
                <p className="field-help">JPEG, PNG, or WebP. Maximum size 5 MB.</p>
                <Issues values={errors.profile_picture} />
                {data.picture_url && <label className="remove-picture-option">
                    <input name="remove_picture" type="checkbox" checked={removed} onChange={event => {
                        setRemoved(event.target.checked);
                        if (event.target.checked) {photoInput.current.value = ""; setPreview("");}
                    }} /> Remove current picture
                </label>}
            </div>
        </div>}
        <div className={`form-grid${password ? " form-grid-single" : ""}`}>
            {Object.entries(data.fields).filter(([name]) => !["profile_picture", "remove_picture"].includes(name))
                .map(([name, spec]) => <Field key={name} name={name} spec={spec} errors={errors[name]} />)}
        </div>
        <div className="form-actions config-editor-actions">
            {!profile && <a href={data.cancel_url} className="btn-secondary">Cancel <small lang="sw">Ghairi</small></a>}
            <button className="btn-primary" disabled={busy} type="submit"><BusyIcon busy={busy} icon={password ? KeyRound : Save} />
                {busy ? "Saving…" : password ? "Change Password" : "Save Changes"}</button>
        </div>
    </form>;
    return profile ? <>
        <div className="list-toolbar"><h1 className="staff-member-title">My Profile <small lang="sw">Wasifu wangu</small></h1>
            <a className="btn-secondary" href={data.change_url}><KeyRound aria-hidden="true" /> Change Password</a></div>
        <div className="profile-layout">
            <aside className="card profile-overview">
                <div className="profile-avatar">{data.picture_url ? <img src={data.picture_url} alt="" /> : data.name.slice(0, 1).toUpperCase()}</div>
                <h2>{data.name}</h2><span className="profile-role">{data.roles.join(", ")}</span>
                <dl className="profile-facts"><div><dt>Username</dt><dd>{data.username}</dd></div>
                    <div><dt>Church</dt><dd>{data.church || "Not assigned"}</dd></div></dl>
            </aside>
            <div className="profile-sections">
                <section className="card profile-settings"><h2>Personal Information</h2>{form}</section>
                {details}
            </div>
        </div>
    </> : <section className="config-editor">
        <h1 className="staff-member-title">{title}<small lang="sw">{password ? "Badili nenosiri" : "Akaunti ya mtumiaji"}</small></h1>
        <div className="card standard-form-card">{form}</div>
    </section>;
}
