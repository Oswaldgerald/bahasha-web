import React, {useEffect, useImperativeHandle, useMemo, useRef, useState} from "react";
import {KeyRound, Mail} from "lucide-react";
import {NETWORK_ERROR} from "./submission";
import {MembershipResult} from "./membershipResult";
import {ApplicationEditor} from "./applicationEditor";
import {draftFrom, draftKeptMessage, needsVerification, withDraft} from "./applicationDraft";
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
    const [draft, setDraft] = useState(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [errors, setErrors] = useState({});
    const [saved, setSaved] = useState(false);

    const editorFields = useMemo(() => record && withDraft(record.fields, draft), [record, draft]);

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

    async function send(url, body, onResponse) {
        setBusy(true);
        setError("");
        setErrors({});
        setSaved(false);
        setMessage("");
        try {
            onResponse(...await post(url, config.csrfToken, body));
        } catch {
            setError(NETWORK_ERROR);
        } finally {
            setBusy(false);
        }
    }

    function showVerified(response, data) {
        if (!response.ok) {
            setError(data.error || NETWORK_ERROR);
            return;
        }
        setRecord(data);
        setEditing(Boolean(draft) && Object.keys(data.fields).length > 0);
    }

    function verify(event) {
        event.preventDefault();
        if (busy || sending) return;
        const body = new FormData(event.currentTarget);
        body.set(kind, value.trim());
        body.set("channel", channel);
        send(config.verifyApplicationUrl, body, showVerified);
    }

    function showSaved(data) {
        setRecord(data);
        setDraft(null);
        setEditing(false);
        setSaved(true);
    }

    function showRefused(response, data, body) {
        if (data.errors) {
            setErrors(data.errors);
            setError("Check the highlighted fields.");
        } else if (needsVerification(response)) {
            setDraft(draftFrom(body, record.fields));
            setEditing(false);
            setRecord(null);
            setError(draftKeptMessage(data.error));
        } else setError(data.error || NETWORK_ERROR);
    }

    function save(event) {
        event.preventDefault();
        if (busy) return;
        const body = new FormData(event.currentTarget);
        if (record.editToken) body.set("edit_token", record.editToken);
        send(config.updateApplicationUrl, body, (response, data) => {
            if (response.ok) showSaved(data);
            else showRefused(response, data, body);
        });
    }

    function cancelEditing() {
        setDraft(null);
        setEditing(false);
        setError("");
        setErrors({});
    }

    return <div className="reg-pending-application">
        {!record ? <form ref={verificationForm} onSubmit={verify}>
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
            {editing && draft && <p role="status">Your unsaved changes are back. Check them, then save. <small lang="sw">Mabadiliko yako yamerudishwa. Yakague, kisha hifadhi.</small></p>}
            {editing && <ApplicationEditor fields={editorFields} busy={busy} errors={errors}
                onSubmit={save} onCancel={cancelEditing} />}
        </div>}
        {error && <p className="reg-lookup-error" role="alert">{error}</p>}
    </div>;
}
