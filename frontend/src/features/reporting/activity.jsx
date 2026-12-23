import React, {useRef, useState} from "react";
import {ListFilter, Send} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {FieldSelect, stamp, Table} from "./reportUI";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";

export function Activity({data, audit, search}) {
    const filters = new URLSearchParams(search);
    const filterName = audit ? "action" : "status";
    const title = audit ? "Audit Logs" : "Notifications";
    return <div className="config-directory">
        <div className="list-toolbar"><h1 className="staff-member-title">{title}
            <small lang="sw">{audit ? "Kumbukumbu za ukaguzi" : "Taarifa"}</small></h1>
            {!audit && <a href={data.create_url} className="btn-primary"><Send aria-hidden="true" /> Send Notification</a>}
        </div>
        <form className="config-filters" method="get" role="search" aria-label={`Filter ${title}`}>
            <div className="form-field"><label htmlFor="activity-search">Search <small className="field-translation" lang="sw">Tafuta</small></label>
                <input type="search" id="activity-search" maxLength={120} name="q" defaultValue={filters.get("q") ?? ""} /></div>
            <FieldSelect name={filterName} label={audit ? "Activity" : "Status"} sw={audit ? "Shughuli" : "Hali"}
                choices={[["", audit ? "All activities" : "All statuses"], ...(audit ? data.actions : data.statuses)]}
                initial={filters.get(filterName) ?? ""} searchable={audit} />
            <div className="config-filter-actions"><button className="btn-primary"><ListFilter aria-hidden="true" /> Filter</button>
                {filters.size > 0 && <a className="btn-secondary" href={window.location.pathname}>Reset</a>}
            </div>
        </form>
        {audit ? <Table title={title} columns={["Activity", "User", "Church", "Entity", "Description"]}
            data={data} empty="No audit activity" rows={data.items.map(row => [row.id, [
                <><strong>{row.action}</strong><small>{stamp(row.created_at)}</small></>, row.actor, row.church ?? "Not assigned",
                row.entity_type ? [row.entity_type, row.entity_id && "#" + row.entity_id].filter(Boolean).join(" ") : "—", row.description,
            ]])} /> : <Table title={title} columns={["Notification", "Church", "Type", "Audience", "Status", "Created By", "Sent At"]}
            data={data} empty="No notifications" rows={data.items.map(row => [row.id, [
                <details className="notice-message"><summary>{row.title}</summary><p>{row.message}</p></details>,
                row.church, row.kind, row.audience,
                <span className={`status-badge ${row.status === "SENT" ? "is-success" : "is-neutral"}`}>{row.status_label}</span>,
                row.author, stamp(row.sent_at),
            ]])} />}
    </div>;
}

const labels = {
    church: ["Church", "Kanisa"], title: ["Title", "Kichwa cha ujumbe"], message: ["Message", "Ujumbe"],
    notification_type: ["Notification Type", "Aina ya taarifa"], target_role: ["Audience", "Walengwa"],
};

export function Compose({data, submitUrl}) {
    const [busy, setBusy] = useState(false);
    const [errors, setErrors] = useState({});
    const heading = useRef(null);

    async function send(event) {
        event.preventDefault();
        if (busy || !window.confirm("Publish this notification to the selected audience?")) return;
        const payload = Object.fromEntries(new FormData(event.currentTarget));
        if (payload.church) payload.church = Number(payload.church);
        setBusy(true); setErrors({});
        try {
            const result = await staffRequest(submitUrl, {method: "POST",
                headers: {"Content-Type": "application/json", "X-CSRFToken": csrfToken()},
                body: JSON.stringify(payload)});
            window.location.assign(result.redirect);
        } catch (failure) {
            setErrors(failure.result?.errors ?? {__all__: [failure.message]});
            setBusy(false);
            requestAnimationFrame(() => heading.current?.focus());
        }
    }
    return <form className="standard-form config-editor" onSubmit={send}>
        <h1 className="staff-member-title">Send Notification <small lang="sw">Tuma taarifa</small></h1>
        <section className="card standard-form-card">
            {Object.keys(errors).length > 0 && <p ref={heading} tabIndex={-1} role="alert">{errors.__all__?.join(" ") || "Review the fields marked below."}</p>}
            <div className="form-grid">{["church", "notification_type", "target_role", "title", "message"].map(name => {
                const field = data.fields[name];
                const [label, sw] = labels[name];
                const id = "notice-" + name;
                const props = {id, name, required: field.required, "aria-invalid": Boolean(errors[name]),
                    "aria-describedby": errors[name] ? id + "-errors" : undefined};
                return <div key={name} className={`form-field${name === "message" ? " form-field-wide" : ""}`}>
                    {field.kind === "select" && !field.disabled ? <FieldSelect name={name} label={label} sw={sw}
                        choices={field.choices} initial={field.value} required={field.required} errorId={errors[name] ? id + "-errors" : undefined} /> : <>
                        <label htmlFor={id}>{label} <small className="field-translation" lang="sw">{sw}</small></label>
                        {field.disabled ? <input id={id} readOnly value={field.choices.find(([key]) => key === field.value)?.[1] ?? "Not assigned"} />
                            : field.kind === "textarea" ? <textarea {...props} rows={7} defaultValue={field.value} />
                            : <input {...props} type={field.kind} maxLength={field.max_length ?? undefined} defaultValue={field.value} />}
                    </>}
                    {errors[name]?.length > 0 && <ul className="errorlist" id={id + "-errors"}>{errors[name].map((error, i) => <li key={i}>{error}</li>)}</ul>}
                </div>;
            })}</div>
        </section>
        <div className="form-actions config-editor-actions">
            <a className="btn-secondary" href={data.cancel_url}>Cancel · Ghairi</a>
            <button type="submit" className="btn-primary" disabled={busy}><BusyIcon busy={busy} icon={Send} /> {busy ? "Publishing…" : "Send Notification"}</button>
        </div>
    </form>;
}
