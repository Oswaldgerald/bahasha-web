import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

const steps = [
    ["Personal details", "Taarifa binafsi", [
        ["full_name", "Full name", "Jina kamili"],
        ["date_of_birth", "Date of birth", "Tarehe ya kuzaliwa", "date"],
        ["birthplace", "Place of birth", "Mahali ulipozaliwa"],
        ["gender", "Gender", "Jinsia"],
        ["marital_status", "Marital status", "Hali ya ndoa"],
        ["profile_picture", "Member photo", "Picha ya msharika", "file"],
    ]],
    ["Church information", "Taarifa za kanisa", [
        ["church", "Church", "Kanisa"],
        ["is_baptized", "Baptized", "Ubatizo"],
        ["baptism_date", "Baptism date", "Tarehe ya ubatizo", "date", "is_baptized"],
        ["is_confirmed", "Confirmed", "Kipaimara"],
        ["confirmation_date", "Confirmation date", "Tarehe ya kipaimara", "date", "is_confirmed"],
        ["volunteer_interest", "Interested in volunteering?", "Ungependa kujitolea kanisani?"],
        ["participates_online_only", "Participates online only", "Anashiriki mtandaoni tu", "checkbox"],
    ]],
    ["Education details", "Taarifa za elimu na kazi", [
        ["education", "Education", "Elimu"],
        ["occupation", "Occupation", "Kazi au shughuli"],
        ["workplace", "Workplace", "Mahali pa kazi"],
        ["professional_skills", "Skills or profession", "Ujuzi au fani"],
    ]],
    ["Residence", "Makazi na mawasiliano", [
        ["phone_country_code", "Country code", "Msimbo wa nchi"],
        ["phone_number", "Phone number", "Namba ya simu", "tel"],
        ["email", "Email", "Barua pepe", "email"],
        ["residence_area", "Area", "Eneo"],
        ["residence_neighborhood", "Neighborhood", "Mtaa"],
        ["residence_directions", "Directions", "Maelekezo ya kufika", "textarea"],
    ]],
    ["Login details", "Taarifa za kuingia", [
        ["username", "Username", "Jina la mtumiaji"],
        ["password", "Password", "Nenosiri", "password"],
        ["password_confirmation", "Confirm password", "Thibitisha nenosiri", "password"],
    ]],
];
const address = [
    ["residence_street", "Street", "Barabara"],
    ["residence_house_number", "House number", "Namba ya nyumba"],
];
const educationStep = 2;
const residenceStep = 3;

function SearchSelect({ options, initial, hint, ...props }) {
    const ref = useRef(null);
    useEffect(() => {
        const select = ref.current;
        if (!window.Choices) return;
        const choices = new window.Choices(select, {
            allowHTML: false, shouldSort: false, itemSelectText: "",
            labelId: select.id + "-label",
            searchPlaceholderValue: hint, noResultsText: "No matches / Hakuna matokeo",
        });
        select.choicesInstance = choices;
        return () => {
            choices.destroy();
            delete select.choicesInstance;
        };
    }, [hint]);
    return <select ref={ref} defaultValue={initial} {...props}>
        {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>;
}

function Field({ definition, config, answers, errors }) {
    const [name, label, sw, type = "text", condition] = definition;
    const [showPassword, setShowPassword] = useState(false);
    const spec = config.fields[name];
    if (!spec) return null;
    const messages = errors[name] || [];
    const hidden = Boolean(condition && answers[condition] !== "true" && !messages.length);
    const id = "id_" + name;
    const props = {
        id, name, required: spec.required, disabled: hidden,
        "aria-invalid": messages.length ? true : undefined,
        "aria-describedby": messages.length ? id + "-errors" : undefined,
    };
    const caption = <>{label} {!spec.required && type !== "checkbox" && <span className="auth-registration-optional">Optional</span>}
        <span className="auth-registration-translation" lang="sw">{sw}</span></>;
    return <div className={"auth-field" + (type === "checkbox" ? " registration-wide" : "")} hidden={hidden}>
        {type === "checkbox" ? <label className="auth-checkbox auth-registration-checkbox">
            <input type="checkbox" {...props} /><span>{caption}</span>
        </label> : <>
            <label id={id + "-label"} htmlFor={id}>{caption}</label>
            <div className="auth-input-wrap auth-registration-input">
                {config.choices[name] ? <SearchSelect {...props} options={config.choices[name]} hint={spec.searchHint}
                    initial={name === "phone_country_code" ? config.countryCode : config.choices[name][0]?.[0]} />
                : type === "textarea" ? <textarea {...props} maxLength={spec.maxLength ?? undefined} rows={2} />
                : <input {...props} type={type === "password" && showPassword ? "text" : type}
                    maxLength={spec.maxLength ?? undefined}
                    autoComplete={name === "username" ? "username" : type === "password" ? "new-password" : undefined}
                    accept={type === "file" ? "image/jpeg,image/png,image/webp" : undefined} />}
                {type === "password" && <button type="button" className="registration-password-toggle"
                    aria-pressed={showPassword} onClick={() => setShowPassword(!showPassword)}>
                    {showPassword ? "Hide" : "Show"}
                </button>}
            </div>
            {type === "file" && <small className="auth-field-help">JPEG, PNG, or WebP (up to 5 MB).</small>}
        </>}
        {messages.length > 0 && <ul id={id + "-errors"} className="errorlist">
            {messages.map(({ message }, index) => <li key={index}>{message}</li>)}
        </ul>}
    </div>;
}

function Registration({ config }) {
    const [current, setCurrent] = useState(0);
    const [answers, setAnswers] = useState({});
    const [errors, setErrors] = useState({});
    const [notice, setNotice] = useState("");
    const [busy, setBusy] = useState(false);
    const formRef = useRef(null);
    const focus = useRef(false);
    const last = current === steps.length - 1;

    function goTo(index) {
        focus.current = true;
        if (index === current) {
            formRef.current.querySelectorAll("legend")[index].focus();
        } else setCurrent(index);
    }

    useEffect(() => {
        if (!focus.current) return;
        focus.current = false;
        formRef.current.querySelectorAll("legend")[current].focus();
    }, [current]);

    function validate(index) {
        const step = formRef.current.querySelectorAll("fieldset")[index];
        const invalid = [...step.elements].find((field) => field.willValidate && !field.validity.valid);
        if (!invalid) return true;
        if (invalid.choicesInstance) {
            const control = invalid.closest(".choices");
            control?.setAttribute("aria-invalid", "true");
            control?.focus();
            invalid.choicesInstance.showDropdown();
        } else invalid.reportValidity();
        return false;
    }

    function advance() {
        if (validate(current)) goTo(current + 1);
    }

    async function submit(event) {
        event.preventDefault();
        if (!last) return advance();
        if (busy || !validate(current)) return;
        const data = new FormData(event.currentTarget);
        if (data.get("password") !== data.get("password_confirmation")) {
            setErrors({ password_confirmation: [{ message: "Passwords do not match. Manenosiri hayafanani." }] });
            return;
        }
        setBusy(true);
        setErrors({});
        setNotice("");
        try {
            const response = await fetch(config.submitUrl, {
                method: "POST", headers: { "X-CSRFToken": config.csrfToken }, body: data,
            });
            const result = response.headers.get("content-type")?.includes("application/json")
                ? await response.json() : {};
            if (response.ok && result.redirect) {
                window.location.assign(result.redirect);
                return;
            }
            if (result.errors) {
                setErrors(result.errors);
                const index = steps.findIndex(([, , fields], position) =>
                    fields.concat(position === residenceStep ? address : []).some(([name]) => result.errors[name]));
                setNotice(result.errors.__all__?.[0]?.message || "Check the highlighted fields. / Kagua sehemu zilizoonyeshwa.");
                if (index >= 0) goTo(index);
            } else setNotice(result.error || "Registration is unavailable. Refresh the page and try again.");
        } catch {
            setNotice("Could not reach Bahasha. Check your connection and try again.");
        } finally {
            setBusy(false);
        }
    }

    const renderField = (definition) => <Field key={definition[0]} {...{ definition, config, answers, errors }} />;
    return <main className="auth-shell">
        <section className="login-card" aria-labelledby="auth-title">
            <header>
                <p className="auth-eyebrow">Bahasha</p>
                <h1 id="auth-title">Member Registration</h1>
                <p className="auth-subtitle" lang="sw">Usajili wa msharika</p>
            </header>
            {!config.available ? <p>Registration is unavailable. Contact your church office.</p> :
                <form ref={formRef} className="auth-form react-registration-form" noValidate onSubmit={submit}
                    onChange={({ target }) => {
                        if (target.name === "is_baptized" || target.name === "is_confirmed") {
                            setAnswers((previous) => ({ ...previous, [target.name]: target.value }));
                            const date = target.name === "is_baptized" ? "baptism_date" : "confirmation_date";
                            setErrors(({ [date]: ignored, ...remaining }) => remaining);
                        }
                        if (target.validity?.valid) target.closest(".choices")?.removeAttribute("aria-invalid");
                    }}>
                    <div className="auth-registration-progress">
                        <p className="auth-registration-status" aria-live="polite">
                            <strong>Step {current + 1} of {steps.length}</strong>
                            <span lang="sw">Hatua ya {current + 1} kati ya {steps.length}</span>
                        </p>
                        <progress value={current + 1} max={steps.length} aria-label="Registration progress" />
                    </div>
                    {notice && <p className="auth-alert auth-alert-error" role="alert">{notice}</p>}
                    {steps.map(([label, sw, fields], index) => <fieldset key={label} className="auth-registration-section" hidden={current !== index}>
                        <legend tabIndex={-1} className="auth-registration-title">{label}<span lang="sw">{sw}</span></legend>
                        <div className="auth-registration-grid">{fields.map(renderField)}</div>
                        {index === residenceStep && <details className="auth-registration-address"
                            open={address.some(([name]) => errors[name]) || undefined}>
                            <summary><strong>Street and house number</strong><span lang="sw">Barabara na namba ya nyumba</span></summary>
                            <div className="auth-registration-grid">{address.map(renderField)}</div>
                        </details>}
                    </fieldset>)}
                    {last && <p className="auth-help auth-registration-note">
                        <span><strong>Church approval required</strong>
                            <span>You can sign in once your church approves your application.</span>
                            <small lang="sw">Utaweza kuingia baada ya kanisa lako kuidhinisha ombi lako.</small>
                        </span>
                    </p>}
                    <div className="auth-registration-actions">
                        {current === 0 ? <a className="btn-secondary" href={config.loginUrl}>
                            <span>Back to sign in<small lang="sw">Rudi kuingia</small></span>
                        </a> : <button type="button" className="btn-secondary" disabled={busy} onClick={() => goTo(current - 1)}>
                            <span>Back<small lang="sw">Rudi</small></span>
                        </button>}
                        {current === educationStep && <button type="button" className="btn-secondary" onClick={() => {
                            for (const [name] of steps[educationStep][2]) formRef.current.elements[name].value = "";
                            advance();
                        }}><span>Skip<small lang="sw">Ruka</small></span></button>}
                        {last ? <button key="submit" type="submit" className="btn-primary" disabled={busy}>
                            <span>{busy ? "Submitting..." : "Submit registration"}<small lang="sw">Tuma ombi</small></span>
                        </button> : <button key="continue" type="button" className="btn-primary" onClick={advance}>
                            <span>Continue<small lang="sw">Endelea</small></span>
                        </button>}
                    </div>
                </form>}
            {!config.available && <a className="auth-back-link" href={config.loginUrl}>Back to sign in</a>}
        </section>
        <p className="auth-footer">Bahasha Church Contribution Management System</p>
    </main>;
}

const root = document.getElementById("react-registration");
const data = document.getElementById("registration-data");
if (root && data) createRoot(root).render(<Registration config={JSON.parse(data.textContent)} />);
