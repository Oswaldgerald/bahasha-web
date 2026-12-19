import React, {useState} from "react";
import {createRoot} from "react-dom/client";
import {ArrowLeft, BadgeCheck, Church, CircleAlert, Eye, EyeOff, KeyRound, Mail} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";

const root = document.getElementById("public-auth-root");
const {submit, login, request} = root.dataset;
const states = {
    registration: ["Registration received", "Ombi lako limepokelewa",
        "Your registration is pending approval. You can sign in once your church approves your account.",
        "Utaweza kuingia baada ya kanisa lako kuidhinisha akaunti yako.", BadgeCheck],
    request: ["Forgot Password?", "Umesahau nenosiri?", "Enter the email address on your account.", "", Church],
    sent: ["Check your email", "Angalia barua pepe yako",
        "If an eligible account matches, you’ll receive a password reset link.",
        "Ikiwa barua pepe inalingana na akaunti inayostahili, utapokea kiungo cha kuweka upya nenosiri.", Mail],
    confirm: ["Choose a new password", "Weka nenosiri jipya", "", "", KeyRound],
    complete: ["Password reset complete", "Nenosiri limebadilishwa",
        "You can now sign in with your new password.", "Sasa unaweza kuingia kwa kutumia nenosiri jipya.", BadgeCheck],
    invalid: ["Reset link expired or invalid", "Kiungo hakitumiki tena",
        "Request a new link to reset your password.", "Omba kiungo kipya cha kuweka upya nenosiri.", CircleAlert],
    setup: ["Create your first password", "Weka nenosiri lako la kwanza", "", "", KeyRound],
    "setup-complete": ["Your password is ready", "Nenosiri lako liko tayari",
        "Sign in with the username in your setup email and the password you just created.",
        "Ingia kwa jina la mtumiaji lililo kwenye barua pepe na nenosiri uliloweka.", BadgeCheck],
    "setup-invalid": ["Setup link expired or invalid", "Kiungo cha kujiandikisha hakitumiki tena",
        "Contact your church office for a new setup link. If you already created a password, sign in or reset it.",
        "Wasiliana na ofisi ya kanisa ili upate kiungo kipya. Ikiwa tayari una nenosiri, ingia au liweke upya.", CircleAlert],
};

function RecoveryField({name, label, type, errors}) {
    const [visible, setVisible] = useState(false);
    const Icon = type === "email" ? Mail : KeyRound;
    return <div className="auth-field">
        <label htmlFor={name}>{label}</label>
        <div className="auth-input-wrap"><Icon aria-hidden="true" />
            <input required id={name} name={name} type={visible ? "text" : type}
                autoComplete={type === "email" ? "email" : "new-password"}
                maxLength={type === "email" ? 254 : undefined}
                aria-invalid={Boolean(errors)} aria-describedby={errors ? name + "-error" : undefined} />
            {type === "password" && <button type="button" className="password-toggle"
                aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
                onClick={() => setVisible(!visible)}>
                {visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
            </button>}
        </div>
        {errors && <p className="auth-alert auth-alert-error" id={name + "-error"} role="alert">{errors.join(" ")}</p>}
    </div>;
}

function PublicAuth() {
    const [mode, setMode] = useState(root.dataset.mode);
    const [busy, setBusy] = useState(false);
    const [errors, setErrors] = useState({});
    const [title, subtitle, message, messageSw, Icon] = states[mode];
    const hasForm = ["request", "confirm", "setup"].includes(mode);
    const fields = mode === "request" ? [["email", "Email address", "email"]]
        : [["new_password1", "New password", "password"], ["new_password2", "Confirm new password", "password"]];
    async function save(event) {
        event.preventDefault();
        if (busy) return;
        setBusy(true);
        setErrors({});
        const values = new FormData(event.currentTarget);
        const headers = {"X-CSRFToken": document.querySelector("#public-auth-csrf input").value};
        if (mode === "request") headers["Content-Type"] = "application/json";
        try {
            const response = await fetch(submit, {method: "POST", headers,
                body: mode === "request" ? JSON.stringify(Object.fromEntries(values)) : values});
            const data = await response.json().catch(() => ({}));
            if (response.ok && data.redirect) window.location.assign(data.redirect);
            else if (mode === "confirm" && response.status === 409) setMode("invalid");
            else if (mode === "setup" && response.status === 409) setMode("setup-invalid");
            else setErrors(data.errors ?? {__all__: [data.detail ?? "The request could not be completed. Try again."]});
        } catch {
            setErrors({__all__: ["Could not reach Bahasha. Try again."]});
        } finally {setBusy(false);}
    }
    return <main className="auth-shell">
        <section className="login-card public-auth-card" aria-labelledby="public-auth-title">
            <header className="auth-header">
                <div className="login-mark"><Icon aria-hidden="true" /></div>
                <div><p className="auth-eyebrow">Bahasha</p><h1 id="public-auth-title">{title}</h1>
                    <p className="auth-subtitle" lang="sw">{subtitle}</p></div>
            </header>
            {message && <div className="public-auth-message"><p>{message}</p>{messageSw && <p lang="sw">{messageSw}</p>}</div>}
            {hasForm && <form className="auth-form" onSubmit={save}>
                {!!errors.__all__?.length && <p className="auth-alert auth-alert-error" role="alert">{errors.__all__.join(" ")}</p>}
                {fields.map(([name, label, type]) => <RecoveryField key={name} name={name} label={label} type={type} errors={errors[name]} />)}
                <button className="btn-primary" disabled={busy} type="submit">
                    <BusyIcon busy={busy} icon={mode === "request" ? Mail : KeyRound} />
                    {busy ? "Submitting…" : mode === "request" ? "Send reset link" : "Set password"}
                </button>
            </form>}
            <div className="recovery-links">
                {["sent", "invalid"].includes(mode) && <a href={request}>Request another link</a>}
                {mode === "setup-invalid" && <a href={request}>Forgot Password?</a>}
                <a className={hasForm || ["sent", "invalid"].includes(mode) ? "auth-back-link" : "btn-primary"} href={login}>
                    <ArrowLeft aria-hidden="true" /> Back to sign in <small lang="sw">Rudi kuingia</small>
                </a>
            </div>
        </section>
    </main>;
}

createRoot(root).render(<PublicAuth />);
