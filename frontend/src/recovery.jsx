import React, {useState} from "react";
import {createRoot} from "react-dom/client";
import {Church, KeyRound, Mail} from "lucide-react";
import {csrfToken} from "./staff/memberTransfer";

const root = document.getElementById("recovery-root");
const {mode, submit, login, request} = root.dataset;
const states = {
    request: ["Forgot Password?", "Weka barua pepe ya akaunti yako."],
    sent: ["Check your email", "If an eligible account matches, you’ll receive a password reset link."],
    confirm: ["Choose a new password", "Weka nenosiri jipya."],
    complete: ["Password reset complete", "You can now sign in with your new password."],
    invalid: ["Reset link expired or invalid", "Request a fresh link to reset your password."],
};

function Recovery() {
    const [busy, setBusy] = useState(false);
    const [errors, setErrors] = useState({});
    const [title, subtitle] = states[mode];
    const fields = mode === "request" ? [["email", "Email address", "email"]]
        : [["new_password1", "New password", "password"], ["new_password2", "Confirm new password", "password"]];
    async function save(event) {
        event.preventDefault();
        if (busy) return;
        setBusy(true);
        setErrors({});
        const values = new FormData(event.currentTarget);
        const headers = {"X-CSRFToken": csrfToken()};
        if (mode === "request") headers["Content-Type"] = "application/json";
        try {
            const response = await fetch(submit, {method: "POST", headers,
                body: mode === "request" ? JSON.stringify(Object.fromEntries(values)) : values});
            const data = await response.json().catch(() => ({}));
            if (response.ok) window.location.assign(data.redirect);
            else setErrors(data.errors ?? {__all__: [data.detail ?? "The request could not be completed. Try again."]});
        } catch {
            setErrors({__all__: ["Could not reach Bahasha. Try again."]});
        } finally {setBusy(false);}
    }
    return <main className="auth-shell">
        <section className="login-card" aria-labelledby="recovery-title">
            <header className="auth-header">
                <div className="login-mark"><Church aria-hidden="true" /></div>
                <div><p className="auth-eyebrow">Bahasha</p><h1 id="recovery-title">{title}</h1>
                    <p className="auth-subtitle" lang={["request", "confirm"].includes(mode) ? "sw" : undefined}>{subtitle}</p></div>
            </header>
            {submit && <form className="auth-form" onSubmit={save}>
                {!!errors.__all__?.length && <p className="auth-alert auth-alert-error" role="alert">{errors.__all__.join(" ")}</p>}
                {fields.map(([name, label, type]) => <div className="auth-field" key={name}>
                    <label htmlFor={name}>{label}</label>
                    <div className="auth-input-wrap"><input required id={name} name={name} type={type}
                        autoComplete={type === "email" ? "email" : "new-password"}
                        aria-invalid={Boolean(errors[name])} aria-describedby={errors[name] ? name + "-error" : undefined} /></div>
                    {errors[name] && <p className="auth-alert auth-alert-error" id={name + "-error"} role="alert">{errors[name].join(" ")}</p>}
                </div>)}
                <button className="btn-primary" disabled={busy} type="submit">
                    {mode === "request" ? <Mail aria-hidden="true" /> : <KeyRound aria-hidden="true" />}
                    {busy ? "Submitting…" : mode === "request" ? "Send reset link" : "Set password"}
                </button>
            </form>}
            <div className="recovery-links">
                {["sent", "invalid"].includes(mode) && <a href={request}>Request another link</a>}
                <a href={login}>Back to sign in</a>
            </div>
        </section>
    </main>;
}

createRoot(root).render(<Recovery />);
