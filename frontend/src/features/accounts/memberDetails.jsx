import React, {useEffect, useState} from "react";
import {Save} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";
import {educationSpec} from "../../shared/forms/memberOptions";
import {Field, Issues} from "./accountFields";

function DetailsForm({fields, url}) {
    const [busy, setBusy] = useState(false);
    const [errors, setErrors] = useState({});
    const [saved, setSaved] = useState(false);

    async function save(event) {
        event.preventDefault();
        if (busy) return;
        const body = JSON.stringify(Object.fromEntries(new FormData(event.currentTarget)));
        setBusy(true);
        setErrors({});
        setSaved(false);
        try {
            await staffRequest(url, {method: "POST", body,
                headers: {"X-CSRFToken": csrfToken(), "Content-Type": "application/json"}});
            setSaved(true);
        } catch (error) {
            setErrors(error.result?.errors ?? {__all__: [error.message]});
        } finally {setBusy(false);}
    }

    return <form className="standard-form" onSubmit={save}>
        {saved && <div className="flash-message success" role="status">Details saved.</div>}
        <div role="alert"><Issues values={errors.__all__} /></div>
        <div className="form-grid">
            {Object.entries(fields).map(([name, spec]) => <Field key={name} name={name}
                spec={name === "education" ? educationSpec(spec) : spec} errors={errors[name]} />)}
        </div>
        <div className="form-actions config-editor-actions">
            <button className="btn-primary" disabled={busy} type="submit"><BusyIcon busy={busy} icon={Save} />
                {busy ? "Saving…" : "Save Details"}</button>
        </div>
    </form>;
}

export function MemberDetails({url}) {
    const [fields, setFields] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        const {signal} = controller;
        staffRequest(url, {signal})
            .then(data => {if (!signal.aborted) setFields(data.fields);})
            .catch(failure => {if (!signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [url, attempt]);
    function retry() {
        setError("");
        setAttempt(attempt + 1);
    }
    return <section className="card profile-settings" aria-labelledby="member-details-title">
        <h2 id="member-details-title">Education, Work and Residence <small lang="sw" className="field-translation">Elimu, kazi na makazi</small></h2>
        {error && <div role="alert">{error} <button type="button" className="btn-secondary" onClick={retry}>Retry</button></div>}
        {!error && !fields && <div role="status">Loading…</div>}
        {fields && <DetailsForm fields={fields} url={url} />}
    </section>;
}
