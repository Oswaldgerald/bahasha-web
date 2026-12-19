import React, {useEffect, useRef, useState} from "react";
import {createRoot} from "react-dom/client";
import {Check, ChevronDown, ChevronLeft, ChevronRight, ListFilter, LockKeyhole, Plus, Save, SquarePen} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {StaffShell} from "../../layouts/shell";
import {clearChoiceError, focusInvalidChoice} from "../../shared/forms/choiceValidation";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";

const root = document.getElementById("staff-root");
const {kind, pageTitle, sessionUrl, url, submitUrl} = root.dataset;
const screens = {
    church: {key: "web_churches", icon: "landmark", sw: "Mipangilio ya kanisa", item: "Church", add: "Add Church",
        fields: [["parish", "Parish"], ["district", "District"], ["location", "Location"]]},
    group: {key: "web_church_groups", icon: "music", sw: "Vikundi vya kanisa", item: "Group", add: "Add Group",
        fields: [["kind", "Type"], ["church", "Church"], ["members", "Members"]]},
    jumuiya: {key: "web_jumuiya", icon: "users-round", sw: "Jumuiya za kanisa", item: "Jumuiya", add: "Add Jumuiya",
        fields: [["church", "Church"], ["leader", "Leader"]]},
};
const screen = screens[kind];
const translations = {
    church: ["Church", "Kanisa"], church_code: ["Church code", "Msimbo wa kanisa"],
    church_name: ["Church name", "Jina la kanisa"], parish: ["Parish", "Usharika"],
    district: ["District", "Wilaya"], location: ["Location", "Mahali"],
    name: ["Name", "Jina"], kind: ["Group type", "Aina ya kikundi"],
    description: ["Description", "Maelezo"], leader_name: ["Leader name", "Jina la kiongozi"],
    is_active: ["Active", "Inatumika"],
};

function FieldErrors({messages, id}) {
    return messages?.length ? <ul className="errorlist" id={id}>
        {messages.map((message, i) => <li key={i}>{message}</li>)}
    </ul> : null;
}

function SearchSelect({choices, initial, searchable = false, ...props}) {
    const ref = useRef(null);
    useEffect(() => {
        if (props.disabled || !window.Choices) return;
        const widget = new window.Choices(ref.current, {
            allowHTML: false, shouldSort: false, itemSelectText: "",
            labelId: props.id + "-label", searchEnabled: searchable || choices.length > 5,
            searchPlaceholderValue: "Search / Tafuta", noResultsText: "No matches / Hakuna matokeo",
        });
        return () => widget.destroy();
    }, [searchable, props.disabled, props.id]);
    const select = <select ref={ref} defaultValue={initial} {...props}
        onInvalid={focusInvalidChoice} onChange={clearChoiceError}>
        {choices.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>;
    return searchable ? select : <div className="config-native-select">{select}<ChevronDown aria-hidden="true" /></div>;
}

async function submitConfig(url, payload) {
    return memberRequest(url, {method: "POST",
        headers: {"Content-Type": "application/json", "X-CSRFToken": csrfToken()},
        body: JSON.stringify(payload)});
}

function Workspace({picker}) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState([]);
    async function apply(event) {
        event.preventDefault();
        if (busy) return;
        const selected = new FormData(event.currentTarget).get("church");
        setBusy(true);
        setError([]);
        try {
            const result = await submitConfig(picker.submit_url, {church: selected ? Number(selected) : null});
            window.location.assign(result.redirect);
        } catch (failure) {
            setError(failure.result?.errors?.church ?? [failure.message]);
            setBusy(false);
        }
    }
    return <section className="card standard-form-card config-workspace" aria-labelledby="workspace-title">
        <div><h2 id="workspace-title">Church Workspace</h2><small lang="sw">Kanisa unalosimamia</small></div>
        <form className="config-workspace-form" onSubmit={apply}>
            <div className="form-field">
                <label htmlFor="working-church" id="working-church-label">Working church <small lang="sw" className="field-translation">Kanisa la kazi</small></label>
                <SearchSelect id="working-church" name="church" initial={picker.field.value} choices={picker.field.choices}
                    searchable aria-invalid={error.length > 0} aria-describedby={error.length ? "workspace-errors" : undefined} />
                <FieldErrors messages={error} id="workspace-errors" />
            </div>
            <button type="submit" className="btn-primary" disabled={busy}><BusyIcon busy={busy} icon={Check} /> {busy ? "Applying…" : "Apply Church"}</button>
        </form>
    </section>;
}

function Pagination({data, params}) {
    if (data.pages < 2) return null;
    function href(page) {
        const query = new URLSearchParams(params);
        query.set("page", page);
        return "?" + query;
    }
    return <nav className="list-pagination" aria-label="Pagination">
        <span>Showing {data.start}–{data.end} of {data.count}</span>
        <div className="pagination-controls">
            {data.page > 1 && <a className="pagination-arrow" href={href(data.page - 1)} aria-label="Previous page"><ChevronLeft aria-hidden="true" /></a>}
            <span>Page {data.page} of {data.pages}</span>
            {data.page < data.pages && <a className="pagination-arrow" href={href(data.page + 1)} aria-label="Next page"><ChevronRight aria-hidden="true" /></a>}
        </div>
    </nav>;
}

function Directory({data, session, params}) {
    const columns = screen.fields.filter(([key]) => key !== "church" || !session.workspace);
    const filtered = ["q", "kind", "status"].some(key => params.get(key));
    return <div className="config-directory">
        <div className="list-toolbar">
            <h1 className="staff-member-title">{pageTitle}<small lang="sw">{screen.sw}</small></h1>
            {data.create_url && <a className="btn-primary" href={data.create_url}><Plus aria-hidden="true" /> {screen.add}</a>}
        </div>
        {data.workspace && <Workspace picker={data.workspace} />}
        <form className="config-filters" method="get" role="search" aria-label={`Filter ${pageTitle}`}>
            <div className="form-field"><label htmlFor="config-search">Search</label>
                <input id="config-search" name="q" type="search" defaultValue={params.get("q") ?? ""} maxLength={120} />
            </div>
            {data.kind_choices.length > 0 && <div className="form-field"><label id="config-kind-label" htmlFor="config-kind">Group type</label>
                <SearchSelect id="config-kind" name="kind" initial={params.get("kind") ?? ""} choices={[["", "All types"], ...data.kind_choices]} />
            </div>}
            <div className="form-field"><label id="config-status-label" htmlFor="config-status">Status</label>
                <SearchSelect id="config-status" name="status" initial={params.get("status") ?? ""}
                    choices={[["", "All statuses"], ["active", "Active"], ["inactive", "Inactive"]]} />
            </div>
            <div className="config-filter-actions">
                <button className="btn-primary"><ListFilter aria-hidden="true" /> Filter</button>
                {filtered && <a className="btn-secondary" href={window.location.pathname}>Reset</a>}
            </div>
        </form>
        <section className="card list-table-card" aria-label={pageTitle}>
            <div className="table-scroll">
                <table className={`data-table list-table responsive-table${data.items.length ? "" : " is-empty"}`}>
                    <thead><tr><th scope="col">{screen.item}</th>
                        {columns.map(([key, label]) => <th scope="col" key={key}>{label}</th>)}
                        <th scope="col">Status</th><th scope="col" className="table-actions-heading">Actions</th>
                    </tr></thead>
                    <tbody>{data.items.length ? data.items.map(item => <tr key={item.id}>
                        <td data-label={screen.item} className="table-primary"><strong>{item.name}</strong>{item.caption && <small>{item.caption}</small>}</td>
                        {columns.map(([key, label]) => <td key={key} data-label={label}>{item.details[key] ?? "—"}</td>)}
                        <td data-label="Status"><span className={`status-badge ${item.is_active ? "is-success" : "is-neutral"}`}>{item.is_active ? "Active" : "Inactive"}</span></td>
                        <td data-label="Actions"><div className="table-actions"><a className="icon-action"
                            href={item.edit_url} aria-label={`Edit ${item.name}`} title="Edit"><SquarePen aria-hidden="true" /></a></div></td>
                    </tr>) : <tr><td colSpan={columns.length + 3} className="table-empty">
                        <strong>{filtered ? "No matching records" : "No records yet"}</strong>
                    </td></tr>}</tbody>
                </table>
            </div>
            <Pagination data={data} params={params} />
        </section>
    </div>;
}

function Editor({data}) {
    const [busy, setBusy] = useState(false);
    const [errors, setErrors] = useState({});
    const errorSummary = useRef(null);
    async function save(event) {
        event.preventDefault();
        if (busy) return;
        const form = new FormData(event.currentTarget);
        const payload = Object.fromEntries(Object.entries(data.fields).filter(([, field]) => !field.disabled)
            .map(([name, field]) => [name, field.kind === "checkbox" ? form.has(name)
                : name === "church" ? (form.get(name) ? Number(form.get(name)) : null) : form.get(name)]));
        setBusy(true);
        setErrors({});
        try {
            const result = await submitConfig(submitUrl, payload);
            window.location.assign(result.redirect);
        } catch (failure) {
            setErrors(failure.result?.errors ?? {__all__: [failure.message]});
            setBusy(false);
            requestAnimationFrame(() => errorSummary.current?.focus());
        }
    }
    return <form className="standard-form config-editor" onSubmit={save}>
        <h1 className="staff-member-title">{pageTitle}<small lang="sw">{screen.sw}</small></h1>
        <section className="card standard-form-card editor-panel">
            {Object.keys(errors).length > 0 && <div className="config-error" tabIndex={-1} ref={errorSummary} role="alert">
                {errors.__all__ ? <FieldErrors messages={errors.__all__} /> : "Review the fields marked below."}
            </div>}
            <div className="form-grid">
                {Object.entries(data.fields).map(([name, field]) => {
                    const [label, sw] = translations[name];
                    const id = "config-" + name;
                    const props = {id, name, disabled: field.disabled, required: field.required,
                        "aria-invalid": Boolean(errors[name]), "aria-describedby": errors[name] ? id + "-errors" : undefined};
                    const labelContent = <>{label} <small className="field-translation" lang="sw">{sw}</small></>;
                    return <div key={name} className={`form-field${["textarea", "checkbox"].includes(field.kind) ? " form-field-wide" : ""}${field.kind === "checkbox" ? " editor-check-field" : ""}`}>
                        {field.kind === "checkbox" ? <label className="config-checkbox">
                            <input {...props} type="checkbox" defaultChecked={field.value} /> <span>{labelContent}</span>
                        </label> : <>
                            <label htmlFor={id} id={id + "-label"}>{labelContent}</label>
                            {field.kind === "select" && field.disabled
                                ? <div className="config-locked-field">
                                    <input {...props} disabled={false} readOnly value={field.choices.find(([key]) => key === field.value)?.[1] ?? "No church assigned"} />
                                    <LockKeyhole aria-hidden="true" />
                                </div>
                                : field.kind === "select" ? <SearchSelect {...props} choices={field.choices} initial={field.value} searchable={name === "church"} />
                                : field.kind === "textarea" ? <textarea {...props} rows={3} defaultValue={field.value} />
                                : <input {...props} type={field.kind} maxLength={field.max_length ?? undefined} defaultValue={field.value} />}
                        </>}
                        <FieldErrors messages={errors[name]} id={id + "-errors"} />
                    </div>;
                })}
            </div>
        </section>
        <div className="form-actions config-editor-actions">
            <a className="btn-secondary" href={data.cancel_url}>Cancel <small lang="sw">Ghairi</small></a>
            <button type="submit" className="btn-primary" disabled={busy}><BusyIcon busy={busy} icon={Save} /> {busy ? "Saving…" : "Save"}</button>
        </div>
    </form>;
}

const params = new URLSearchParams(window.location.search);
function Configuration() {
    const [state, setState] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        const options = {signal: controller.signal};
        Promise.all([staffRequest(sessionUrl, options), staffRequest(url + (submitUrl ? "" : window.location.search), options)])
            .then(([session, data]) => {if (!controller.signal.aborted) setState({session, data});})
            .catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt]);
    if (!state) return <main className="staff-bootstrap" role={error ? "alert" : "status"}>
        {error || "Loading…"}
        {error && <button type="button" className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>}
    </main>;
    return <StaffShell session={state.session} page={{key: screen.key, icon: screen.icon, title: pageTitle}}>
        {submitUrl ? <Editor data={state.data} /> : <Directory {...state} params={params} />}
    </StaffShell>;
}

createRoot(root).render(<Configuration />);
