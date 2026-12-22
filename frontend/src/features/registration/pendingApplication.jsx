import React, {useState} from "react";
import {KeyRound} from "lucide-react";
import {NETWORK_ERROR} from "./submission";
import {MembershipResult} from "./membershipResult";
import {ApplicationEditor} from "./applicationEditor";

async function post(url, token, body) {
    const response = await fetch(url, {method: "POST", headers: {"X-CSRFToken": token}, body});
    return [response, await response.json().catch(() => ({error: NETWORK_ERROR}))];
}

export function PendingApplication({config, phone, verificationForm, resultRef}) {
    const [record, setRecord] = useState(null);
    const [editing, setEditing] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [errors, setErrors] = useState({});
    const [saved, setSaved] = useState(false);

    async function submit(event, verify) {
        event.preventDefault();
        if (busy) return;
        const body = new FormData(event.currentTarget);
        if (verify) body.set("phone_number", phone.trim());
        setBusy(true);
        setError("");
        setErrors({});
        setSaved(false);
        try {
            const [response, data] = await post(
                verify ? config.verifyApplicationUrl : config.updateApplicationUrl, config.csrfToken, body,
            );
            if (response.ok) {
                setRecord(data);
                setEditing(false);
                setSaved(!verify);
            } else if (data.errors) {
                setErrors(data.errors);
                setError("Check the highlighted fields.");
            } else {
                if (!verify && [403, 409].includes(response.status)) {
                    setEditing(false);
                    setRecord(null);
                }
                setError(data.error || NETWORK_ERROR);
            }
        } catch {
            setError(NETWORK_ERROR);
        } finally {
            setBusy(false);
        }
    }

    return <div className="reg-pending-application">
        {!record ? <form ref={verificationForm} onSubmit={event => submit(event, true)}>
            <label htmlFor="application-code">Verification code <small lang="sw">Msimbo wa uthibitisho</small></label>
            <div className="reg-lookup-controls">
                <input id="application-code" name="code" inputMode="numeric" autoComplete="one-time-code"
                    required maxLength={17} disabled={busy} />
                <button type="submit" className="reg-btn reg-btn-filled" disabled={busy || !phone.trim()}>
                    <KeyRound aria-hidden="true" /> {busy ? "Verifying..." : "Verify and check status"}
                </button>
            </div>
            <p>Ask your church office for a verification code to check or update your pending application.</p>
        </form> : <div className="reg-lookup-result" ref={resultRef} tabIndex={-1}>
            <MembershipResult record={record} identifier={phone.trim()} identifierLabel="Registered phone number"
                onEdit={Object.keys(record.fields).length ? () => setEditing(true) : undefined} editing={editing} />
            {saved && <p role="status">Application details saved.</p>}
            {editing && <ApplicationEditor fields={record.fields} busy={busy} errors={errors}
                onSubmit={event => submit(event, false)} onCancel={() => {
                    setEditing(false);
                    setError("");
                    setErrors({});
                }} />}
        </div>}
        {error && <p className="reg-lookup-error" role="alert">{error}</p>}
    </div>;
}
