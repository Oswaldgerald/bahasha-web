import React, {useRef, useState} from "react";
import {KeyRound, Mail} from "lucide-react";
import {NETWORK_ERROR} from "./submission";

export function ResubmissionVerification({config, registration, onCancel, onVerified}) {
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const codeInput = useRef(null);

    async function submit(event) {
        event.preventDefault();
        await request(true, new FormData(event.currentTarget).get("code"));
    }

    async function request(verify, code) {
        if (busy) return;
        setBusy(true);
        setError("");
        const body = new FormData();
        body.set("purpose", "resubmission");
        body.set("channel", "email");
        for (const name of ["phone_number", "phone_country_code"]) body.set(name, registration.get(name) || "");
        if (verify) body.set("code", code);
        try {
            const response = await fetch(verify ? config.verifyApplicationUrl : config.emailApplicationCodeUrl, {
                method: "POST", headers: {"X-CSRFToken": config.csrfToken}, body,
            });
            const data = await response.json();
            if (!response.ok) setError(data.error || NETWORK_ERROR);
            else if (verify && data.verified) onVerified();
            else if (!verify) {
                setMessage(data.message);
                codeInput.current.focus();
            } else setError(NETWORK_ERROR);
        } catch {
            setError(NETWORK_ERROR);
        } finally {
            setBusy(false);
        }
    }

    return <form className="reg-member-lookup reg-pending-application" onSubmit={submit}>
        <h2>Verify your email <small lang="sw">Thibitisha barua pepe yako</small></h2>
        <p>The code is sent to the email on your previous application. If you can no longer access it, contact your church office.</p>
        <button type="button" className="reg-btn reg-btn-outlined" disabled={busy} onClick={() => request(false)}>
            <Mail aria-hidden="true" /> {message ? "Resend code by email" : "Send code by email"}
        </button>
        {message && <p role="status">{message}</p>}
        <div className="reg-email-delivery">
            <label htmlFor="resubmission-code">Verification code <small lang="sw">Msimbo wa uthibitisho</small></label>
            <div className="reg-lookup-controls">
                <input id="resubmission-code" ref={codeInput} name="code" autoComplete="one-time-code"
                    inputMode="numeric" required maxLength={17} />
                <button type="submit" className="reg-btn reg-btn-filled" disabled={busy}>
                    <KeyRound aria-hidden="true" /> Verify and submit again
                </button>
            </div>
        </div>
        {error && <p className="reg-lookup-error" role="alert">{error}</p>}
        <button type="button" className="reg-btn reg-btn-outlined" disabled={busy} onClick={onCancel}>Back to registration</button>
    </form>;
}
