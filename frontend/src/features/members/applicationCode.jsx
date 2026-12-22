import React, {useRef, useState} from "react";
import {KeyRound} from "lucide-react";
import {csrfToken} from "../../shared/api/staffRequest";

export function ApplicationCode({member, disabled}) {
    const dialog = useRef(null);
    const [result, setResult] = useState(null);
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);

    async function issue(event) {
        event.preventDefault();
        setBusy(true);
        setError("");
        try {
            const response = await fetch(member.application_code_url, {
                method: "POST", headers: {"X-CSRFToken": csrfToken()},
                body: new FormData(event.currentTarget),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Could not issue a verification code.");
            setResult(data);
        } catch (failure) {
            setError(failure.message);
        } finally {
            setBusy(false);
        }
    }

    return <>
        <button type="button" className="member-action" disabled={disabled} onClick={() => dialog.current.showModal()}>
            <KeyRound aria-hidden="true" /> Issue verification code
        </button>
        <dialog ref={dialog} className="member-code-dialog" aria-label={`Verification code for ${member.name}`}
            onCancel={event => {if (busy) event.preventDefault();}}
            onClose={() => {setResult(null); setError("");}}>
            <h2>Verification code</h2>
            <p>{member.name} · {member.phone}</p>
            {result ? <>
                <p role="status"><strong className="member-code-value">{result.code.match(/.{1,4}/g).join(" ")}</strong></p>
                <p>Share in person or using the registered contact. Expires in {result.minutes} minutes.</p>
            </> : <form onSubmit={issue}>
                <p>A new verification code replaces any previous code for this application.</p>
                <label><input type="checkbox" name="identity_verified" value="yes" required /> I verified the applicant’s identity.</label>
                {error && <p role="alert">{error}</p>}
                <div className="form-actions"><button type="submit" className="btn-primary" disabled={busy}>
                    <KeyRound aria-hidden="true" /> {busy ? "Issuing..." : "Generate verification code"}
                </button></div>
            </form>}
            <div className="form-actions"><button type="button" className="btn-secondary" disabled={busy}
                onClick={() => dialog.current.close()}>Close</button></div>
        </dialog>
    </>;
}
