import React, { useEffect, useRef, useState } from "react";
import { LogIn, Mail, MessageSquareText, Search } from "lucide-react";
import { NETWORK_ERROR } from "./submission";
import { PendingApplication } from "./pendingApplication";
import { MembershipResult } from "./membershipResult";

const LOOKUP_DRAFT = "bahasha:membership-lookup";
const BAHASHA = "bahasha_number";
const PHONE = "phone_number";

function readDraft() {
    try {
        const draft = JSON.parse(sessionStorage.getItem(LOOKUP_DRAFT));
        if ([BAHASHA, PHONE].includes(draft?.kind) && typeof draft.value === "string") return draft;
    } catch {
        // Ignore obsolete drafts or unavailable storage.
    }
    return { kind: BAHASHA, value: "" };
}

function saveDraft(draft) {
    try {
        if (draft) sessionStorage.setItem(LOOKUP_DRAFT, JSON.stringify(draft));
        else sessionStorage.removeItem(LOOKUP_DRAFT);
    } catch {
        // Lookup still works when browser storage is unavailable.
    }
}

function VerificationOptions() {
    return <fieldset className="reg-lookup-verification" disabled>
        <legend>Verification method <small lang="sw">Njia ya uthibitisho</small></legend>
        <div className="reg-lookup-channels">
            {[[Mail, "Email"], [MessageSquareText, "SMS"]].map(([Icon, label]) =>
                <label key={label}>
                    <input type="radio" name="verification_channel" value={label.toLowerCase()} />
                    <Icon aria-hidden="true" />
                    <span>{label} <small>Not available yet</small></span>
                </label>
            )}
        </div>
    </fieldset>;
}

export function MembershipLookup({ config }) {
    const [{ kind, value }, setIdentifier] = useState(readDraft);
    const [member, setMember] = useState(null);
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);
    const verificationForm = useRef(null);
    const applicationResult = useRef(null);
    const byPhone = kind === PHONE;

    useEffect(() => {
        if (config.signedIn) saveDraft(null);
    }, [config.signedIn]);

    function changeIdentifier(next) {
        setIdentifier(next);
        setMember(null);
        setError("");
    }

    async function lookup(event) {
        event.preventDefault();
        if (busy) return;
        const enteredNumber = value.trim();
        if (!enteredNumber) {
            setError(byPhone ? "Enter your registered phone number." : "Enter your Bahasha number.");
            return;
        }
        function signIn() {
            saveDraft({ kind, value: enteredNumber });
            window.location.assign(config.memberLoginUrl);
        }
        if (!config.signedIn) {
            if (!byPhone) signIn();
            else if (verificationForm.current) verificationForm.current.requestSubmit();
            else applicationResult.current?.focus();
            return;
        }
        setBusy(true);
        setMember(null);
        setError("");
        const body = new FormData();
        body.set(kind, enteredNumber);
        try {
            const response = await fetch(config.lookupUrl, {
                method: "POST",
                headers: { "X-CSRFToken": config.csrfToken },
                body,
            });
            if (response.status === 401) {
                signIn();
                return;
            }
            const data = await response.json();
            if (response.ok) setMember(data);
            else setError(data.error || NETWORK_ERROR);
        } catch {
            setError(NETWORK_ERROR);
        } finally {
            setBusy(false);
        }
    }

    return <div className="reg-member-lookup">
        <h2>Membership status <small lang="sw">Hali ya usharika</small></h2>
        <form onSubmit={lookup}>
            <fieldset className="reg-lookup-verification reg-lookup-identifiers" disabled={busy}>
                <legend>Search by <small lang="sw">Tafuta kwa</small></legend>
                <div className="reg-lookup-channels">
                    {[[BAHASHA, "Bahasha number"], [PHONE, "Phone number"]].map(([key, label]) =>
                        <label key={key}>
                            <input type="radio" name="lookup_kind" value={key} checked={kind === key}
                                onChange={() => changeIdentifier({ kind: key, value: "" })} />
                            {label}
                        </label>
                    )}
                </div>
            </fieldset>
            <label htmlFor="lookup-number">{byPhone ? "Registered phone number" : "Bahasha number"}
                <small lang="sw">{byPhone ? "Namba ya simu iliyosajiliwa" : "Namba ya bahasha"}</small>
            </label>
            <div className="reg-lookup-controls">
                <input id="lookup-number" name={kind} type={byPhone ? "tel" : "search"} required
                    maxLength={byPhone ? 30 : 100} placeholder={byPhone ? "e.g. 0712 345 678 or +255 712 345 678" : undefined}
                    autoComplete="off" readOnly={busy} value={value}
                    onChange={event => changeIdentifier({ kind, value: event.target.value })} />
                <button className="reg-btn reg-btn-filled reg-lookup-search" type="submit" disabled={busy}
                    aria-label="Search membership" title="Search membership">
                    <Search aria-hidden="true" />
                </button>
            </div>
            {!config.signedIn && <>
                {!byPhone && <VerificationOptions />}
                {!byPhone && <button className="reg-btn reg-btn-filled" type="submit">
                    <LogIn aria-hidden="true" /> Sign in to check
                </button>}
            </>}
        </form>
        {!config.signedIn && byPhone && <PendingApplication key={value} config={config} phone={value}
            verificationForm={verificationForm} resultRef={applicationResult} />}
        {!config.signedIn && !byPhone && <p>Still waiting for approval? Search by your registered phone number.</p>}
        {error && <p role="alert" className="reg-lookup-error">{error}</p>}
        {member && <div className="reg-lookup-result">
            <MembershipResult record={member} identifier={member.number} identifierLabel="Bahasha number" editUrl={member.editUrl} />
        </div>}
    </div>;
}
