import React, {useEffect, useImperativeHandle, useRef, useState} from "react";
import {KeyRound, Mail} from "lucide-react";
import {NETWORK_ERROR} from "./submission";
import {MembershipResult} from "./membershipResult";
import {ApplicationEditor} from "./applicationEditor";
import {sendButtonLabel, useResendCountdown} from "./resendCountdown";

async function post(url, token, body) {
    const response = await fetch(url, {method: "POST", headers: {"X-CSRFToken": token}, body});
    return [response, await response.json().catch(() => ({error: NETWORK_ERROR}))];
}

export function PendingApplication({config, kind, value, ref}) {
    const byPhone = kind === "phone_number";
    const verificationForm = useRef(null);
    const resultRef = useRef(null);
    const codeInput = useRef(null);
    const focusCode = useRef(false);
    const [channel, setChannel] = useState(config.emailApplicationCodeUrl ? "email" : "office");
    const [sending, setSending] = useState(false);
    const [resendWait, startResendWait] = useResendCountdown();
    const [message, setMessage] = useState("");
    const [record, setRecord] = useState(null);
    const [editing, setEditing] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [errors, setErrors] = useState({});
    const [saved, setSaved] = useState(false);

    useEffect(() => {if (record) resultRef.current?.focus();}, [record]);
    useEffect(() => {
        if (!sending && focusCode.current) {
            focusCode.current = false;
            codeInput.current?.focus();
        }
    }, [sending]);

    useImperativeHandle(ref, () => ({
        search() {
            if (record) resultRef.current?.focus();
            else if (!busy && !sending) {
                if (channel === "email" && !codeInput.current?.value.trim()) {
                    if (message || resendWait) codeInput.current?.focus();
                    else sendCode();
                } else verificationForm.current?.requestSubmit();
            }
        },
    }));

    async function sendCode() {
        if (busy || sending || resendWait || !value.trim()) return;
        setSending(true);
        setError("");
        setMessage("");
        const body = new FormData();
        body.set(kind, value.trim());
        try {
            const [response, data] = await post(config.emailApplicationCodeUrl, config.csrfToken, body);
            if (response.ok) {
                setMessage(data.message);
                startResendWait(data.retryAfter);
                focusCode.current = true;
            }
            else setError(data.error || NETWORK_ERROR);
        } catch {
            setError(NETWORK_ERROR);
        } finally {
            setSending(false);
        }
    }

    async function submit(event, verify) {
        event.preventDefault();
        if (busy || sending) return;
        const body = new FormData(event.currentTarget);
        if (verify) {
            body.set(kind, value.trim());
            body.set("channel", channel);
        } else if (record?.editToken) body.set("edit_token", record.editToken);
        setBusy(true);
        setError("");
        setErrors({});
        setSaved(false);
        setMessage("");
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
            {config.emailApplicationCodeUrl && <>
                <fieldset className="reg-lookup-verification reg-lookup-identifiers" disabled={busy || sending}>
                    <legend>Verification method <small lang="sw">Njia ya uthibitisho</small></legend>
                    <div className="reg-lookup-channels">
                        {[["email", "Email", "Barua pepe"], ...(byPhone ? [["office", "Church office", "Ofisi ya kanisa"]] : [])].map(([key, label, sw]) =>
                            <label key={key}>
                                <input type="radio" name="application_channel" value={key} checked={channel === key}
                                    onChange={() => {setChannel(key); setError(""); setMessage("");}} />
                                <span>{label} <small lang="sw">{sw}</small></span>
                            </label>,
                        )}
                    </div>
                </fieldset>
                {channel === "email" && <div className="reg-email-delivery">
                    <button type="button" className="reg-btn reg-btn-outlined" onClick={sendCode}
                        disabled={busy || sending || resendWait > 0 || !value.trim()}>
                        <Mail aria-hidden="true" /> {sendButtonLabel(sending, resendWait, Boolean(message))}
                    </button>
                    {message && <p role="status">{message}</p>}
                </div>}
            </>}
            <label htmlFor="application-code">Verification code <small lang="sw">Msimbo wa uthibitisho</small></label>
            <div className="reg-lookup-controls">
                <input key={channel} ref={codeInput} id="application-code" name="code" inputMode="numeric" autoComplete="one-time-code"
                    required maxLength={17} disabled={busy || sending} />
                <button type="submit" className="reg-btn reg-btn-filled" disabled={busy || sending || !value.trim()}>
                    <KeyRound aria-hidden="true" /> {busy ? "Verifying..." : "Verify and check status"}
                </button>
            </div>
            {channel === "office" && <p>Ask your church office for a verification code to check or update your pending application.</p>}
        </form> : <div className="reg-lookup-result" ref={resultRef} tabIndex={-1}>
            <MembershipResult record={record} identifier={byPhone ? value.trim() : record.number || value.trim()}
                identifierLabel={byPhone ? "Registered phone number" : "Bahasha number"}
                onEdit={Object.keys(record.fields).length ? () => setEditing(true) : undefined} editing={editing} />
            {saved && <p role="status">Details saved.</p>}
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
