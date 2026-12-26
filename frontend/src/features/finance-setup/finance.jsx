import React, {useEffect, useRef, useState} from "react";
import {BadgeDollarSign, Building2, CalendarPlus, ChevronLeft, ChevronRight, CircleCheck, Gift,
    HandHeart, HeartHandshake, Landmark, ListFilter, LockKeyhole, Plus, Save, Scale, SquarePen,
    Tractor, UsersRound} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {DateField} from "../../shared/ui/dateField";
import {clearChoiceError, focusInvalidChoice} from "../../shared/forms/choiceValidation";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";

const screens = {
    categories: ["Aina za sadaka", "Add Category",
        [["frequency", "Frequency"], ["order", "Display order"], ["suggested", "Suggested (TZS)"], ["rules", "Mobile Card"]]],
    "financial-years": ["Miaka ya fedha", "Add Financial Year",
        [["start", "Start date"], ["end", "End date"]]],
    weeks: ["Wiki za sadaka", "Add Week",
        [["year", "Financial year"], ["date", "Sunday date"], ["closed", "Collection"]]],
    "annual-targets": ["Ahadi za mwaka", "Add Annual Target",
        [["year", "Year"], ["category", "Category"], ["target", "Target"], ["contributed", "Contributed"],
            ["remaining", "Remaining"], ["completion", "Completion"]]],
};
const money = new Intl.NumberFormat("en-TZ", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const dateFormat = new Intl.DateTimeFormat("en-TZ", {dateStyle: "medium", timeZone: "Africa/Dar_es_Salaam"});
const labels = {
    church: ["Church", "Kanisa"], name: ["Name", "Jina"], name_sw: ["Swahili name", "Jina la Kiswahili"],
    key: ["Mobile key", "Kitambulisho"], code: ["Code", "Msimbo"], description: ["Description", "Maelezo"],
    frequency: ["Frequency", "Marudio"], icon_key: ["Card icon", "Alama ya kadi"], theme_color: ["Card color", "Rangi ya kadi"],
    display_order: ["Display order", "Mpangilio"], suggested_amount: ["Suggested amount (TZS)", "Kiasi kinachopendekezwa"],
    minimum_amount: ["Minimum amount (TZS)", "Kiasi cha chini"], maximum_amount: ["Maximum amount (TZS)", "Kiasi cha juu"],
    is_mobile_visible: ["Show in mobile app", "Onyesha kwenye simu"], allows_member_payment: ["Allow member payments", "Ruhusu malipo"],
    allows_catch_up: ["Allow catch-up payments", "Ruhusu kulipia wiki zilizopita"], is_active: ["Active", "Inatumika"],
    year: ["Year", "Mwaka"], start_date: ["Start date", "Tarehe ya kuanza"], end_date: ["End date", "Tarehe ya mwisho"],
    financial_year: ["Financial year", "Mwaka wa fedha"], week_number: ["Week number", "Namba ya wiki"],
    sunday_date: ["Sunday date", "Tarehe ya Jumapili"], is_closed: ["Closed", "Imefungwa"],
    member: ["Member", "Msharika"], category: ["Contribution category", "Aina ya sadaka"],
    target_amount: ["Annual pledge (TZS)", "Ahadi ya mwaka"], opening_amount: ["Opening contribution (TZS)", "Kiasi cha awali"],
    weekly_amount: ["Weekly pledge (TZS)", "Kiasi cha kila Jumapili"], confirm_weekly_amount: ["Confirm annual pledge", "Thibitisha ahadi ya mwaka"],
};
const moneyFields = new Set(["suggested_amount", "minimum_amount", "maximum_amount", "target_amount", "weekly_amount", "opening_amount"]);
const hints = {opening_amount: "Only money received before it was recorded in Bahasha. Posted contributions are added automatically."};
const relationships = ["financial_year", "member", "category"];
const categoryIcons = {"hand-heart": HandHeart, landmark: Landmark, scale: Scale, "users-round": UsersRound,
    tractor: Tractor, gift: Gift, "heart-handshake": HeartHandshake, "badge-dollar-sign": BadgeDollarSign, "building-2": Building2};

async function post(endpoint, payload) {
    return staffRequest(endpoint, {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": csrfToken()},
        body: JSON.stringify(payload)});
}

function Badge({children, active}) {
    return <span className={`status-badge ${active ? "is-success" : "is-neutral"}`}>{children}</span>;
}

function cell(row, name) {
    const d = row.details;
    const CardIcon = categoryIcons[d.icon] ?? HandHeart;
    if (name === "rules") return <div className="finance-badges">
        <span className="finance-color" style={{color: d.color}} title={d.color}><CardIcon aria-hidden="true" /></span>
        <Badge active={d.mobile}>{d.mobile ? "Mobile visible" : "Web only"}</Badge>
        {d.payment && <Badge active>Payments</Badge>}{d.catch_up && <Badge active>Catch-up</Badge>}
    </div>;
    if (name === "closed") return <Badge active={!d.closed}>{d.closed ? "Closed" : "Open"}</Badge>;
    if (["start", "end", "date"].includes(name)) return dateFormat.format(new Date(d[name]));
    if (name === "completion") return money.format(d[name]) + "%";
    if (["target", "contributed", "remaining"].includes(name)) return "TZS " + money.format(d[name]);
    if (name === "suggested") return d[name] == null ? "Flexible" : money.format(d[name]);
    return d[name] ?? "—";
}

function Directory({data, workspace, refresh, kind, pageTitle, search}) {
    const [translation, add, columns] = screens[kind];
    const filters = new URLSearchParams(search);
    function pageHref(page) {
        const params = new URLSearchParams(filters);
        params.set("page", page);
        return "?" + params;
    }
    const [busy, setBusy] = useState(false);
    const [notice, setNotice] = useState(null);
    const showStatus = kind !== "annual-targets";
    async function changeWeek(row, action) {
        if (busy || !window.confirm(`${action === "activate" ? "Activate" : "Close"} ${row.name}?`)) return;
        setBusy(true); setNotice(null);
        try {
            const result = await post(row.action_url, {action});
            setNotice({text: result.message});
            if ((filters.get("page") ?? "1") !== "1") window.location.assign(pageHref(1));
            else await refresh();
        } catch (failure) {setNotice({error: true, text: failure.message});}
        finally {setBusy(false);}
    }
    return <div className="config-directory">
        <div className="list-toolbar"><h1 className="staff-member-title">{pageTitle}<small lang="sw">{translation}</small></h1>
            <div className="list-toolbar-actions">
                {data.generate_url && <a className="btn-secondary" href={data.generate_url}><CalendarPlus aria-hidden="true" /> Generate Weeks</a>}
                <a className="btn-primary" href={data.create_url}><Plus aria-hidden="true" /> {add}</a>
            </div>
        </div>
        <form className="config-filters" method="get" role="search" aria-label={`Filter ${pageTitle}`}>
            <div className="form-field"><label htmlFor="finance-q">Search</label>
                <input id="finance-q" name="q" type="search" maxLength={120} defaultValue={filters.get("q") ?? ""} /></div>
            {showStatus && <div className="form-field"><label htmlFor="finance-status">Status</label>
                <select id="finance-status" name="status" defaultValue={filters.get("status") ?? ""}>
                    <option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option>
                    {kind === "weeks" && <><option value="open">Open</option><option value="closed">Closed</option></>}
                </select></div>}
            <div className="config-filter-actions"><button className="btn-primary"><ListFilter aria-hidden="true" /> Filter</button>
                {(filters.get("q") || filters.get("status")) && <a className="btn-secondary" href={window.location.pathname}>Reset</a>}</div>
        </form>
        {notice && <div className={`flash-message ${notice.error ? "error" : "success"}`} role={notice.error ? "alert" : "status"}>{notice.text}</div>}
        <section className="card list-table-card" aria-label={pageTitle}>
            <div className="table-scroll"><table className={`data-table list-table responsive-table${data.items.length ? "" : " is-empty"}`}>
                <thead><tr><th scope="col">{kind === "weeks" ? "Period" : kind === "annual-targets" ? "Member" : "Name"}</th>
                    {!workspace && <th scope="col">Church</th>}
                    {columns.map(([id, label]) => <th scope="col" key={id}>{label}</th>)}
                    {showStatus && <th scope="col">Status</th>}<th scope="col" className="table-actions-heading">Actions</th>
                </tr></thead>
                <tbody>{data.items.length ? data.items.map(row => <tr key={row.id}>
                    <td data-label={kind === "weeks" ? "Period" : kind === "annual-targets" ? "Member" : "Name"} className="table-primary">
                        <strong>{row.name}</strong>{row.subtitle && <small>{row.subtitle}</small>}
                        {kind === "weeks" && row.details.current && <small>Current period</small>}
                    </td>
                    {!workspace && <td data-label="Church">{row.church}</td>}
                    {columns.map(([id, label]) => <td key={id} data-label={label}>{cell(row, id)}</td>)}
                    {showStatus && <td data-label="Status"><Badge active={row.details.active}>{row.details.active ? "Active" : "Inactive"}</Badge></td>}
                    <td data-label="Actions"><div className="table-actions">
                        <a className="icon-action" href={row.edit_url} title="Edit" aria-label={`Edit ${row.name}`}><SquarePen aria-hidden="true" /></a>
                        {row.action_url && !row.details.active && <button className="icon-action is-success" type="button" disabled={busy} title="Activate week"
                            aria-label={`Activate ${row.name}`} onClick={() => changeWeek(row, "activate")}><CircleCheck aria-hidden="true" /></button>}
                        {row.action_url && !row.details.closed && <button className="icon-action is-danger" type="button" disabled={busy} title="Close week"
                            aria-label={`Close ${row.name}`} onClick={() => changeWeek(row, "close")}><LockKeyhole aria-hidden="true" /></button>}
                    </div></td>
                </tr>) : <tr><td colSpan={columns.length + 2 + Number(!workspace) + Number(showStatus)} className="table-empty">
                    <strong>No matching records</strong></td></tr>}</tbody>
            </table></div>
            {data.pages > 1 && <nav className="list-pagination" aria-label="Pagination"><span>Showing {data.start}–{data.end} of {data.count}</span>
                <div className="pagination-controls">
                    {data.page > 1 && <a className="pagination-arrow" href={pageHref(data.page - 1)} aria-label="Previous page"><ChevronLeft aria-hidden="true" /></a>}
                    <span>Page {data.page} of {data.pages}</span>
                    {data.page < data.pages && <a className="pagination-arrow" href={pageHref(data.page + 1)} aria-label="Next page"><ChevronRight aria-hidden="true" /></a>}
                </div></nav>}
        </section>
    </div>;
}

function Select({field, value, onChange, ...props}) {
    const ref = useRef(null);
    useEffect(() => {
        if (!window.Choices) return;
        const instance = new window.Choices(ref.current, {allowHTML: false, shouldSort: false,
            itemSelectText: "", searchEnabled: field.choices.length > 5,
            searchPlaceholderValue: "Search / Tafuta", noResultsText: "No matches / Hakuna matokeo", labelId: props.id + "-label"});
        return () => instance.destroy();
    }, [props.name, props.id]);
    return <select ref={ref} {...props} defaultValue={value} onInvalid={focusInvalidChoice}
        onChange={event => {clearChoiceError(event); onChange(event.target.value);}}>
        {field.choices.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
    </select>;
}

function ErrorList({messages, id}) {
    return messages?.length ? <ul className="errorlist" id={id}>{messages.map((message, i) => <li key={i}>{message}</li>)}</ul> : null;
}

function MissingHint({missing, id}) {
    if (!missing) return null;
    return <p id={id} className="field-help">{missing.message} {missing.url
        ? <a href={missing.url}>{missing.action}</a> : "Ask your church administrator to add one."}</p>;
}

function FinanceField({name, field, value, errors, missing, update}) {
    const id = "finance-" + name;
    const [label, sw] = labels[name];
    const caption = <>{label} <small className="field-translation" lang="sw">{sw}</small></>;
    const hint = hints[name];
    const describedBy = [hint && id + "-hint", missing && id + "-missing", errors && id + "-errors"].filter(Boolean).join(" ");
    const props = {id, name, required: field.required, "aria-invalid": Boolean(errors), "aria-describedby": describedBy || undefined};
    return <div className={`form-field${field.kind === "textarea" ? " form-field-wide" : ""}${field.kind === "checkbox" ? " editor-check-field" : ""}`}>
        {field.kind === "checkbox" ? <label className="config-checkbox"><input {...props} type="checkbox" checked={value}
            onChange={event => update(event.target.checked)} /> {caption}</label> : <>
            <label id={id + "-label"} htmlFor={id}>{caption}</label>
            {field.disabled ? <input id={id} readOnly value={field.choices.find(([option]) => option === value)?.[1] ?? "Not assigned"} />
                : field.kind === "select" ? <Select {...props} field={field} value={value} onChange={update} />
                : field.kind === "textarea" ? <textarea {...props} rows={3} value={value} onChange={event => update(event.target.value)} />
                : field.kind === "date" ? <DateField {...props} label={label} value={value ?? ""}
                    onChange={update} />
                : <input {...props} type={field.kind} value={value || (field.kind === "color" ? "#1e4a7a" : "")}
                    step={moneyFields.has(name) ? "0.01" : undefined} min={moneyFields.has(name) ? 0 : undefined}
                    maxLength={field.max_length ?? undefined} onChange={event => update(event.target.value)} />}
        </>}
        {hint && <small id={id + "-hint"}>{hint}</small>}
        <MissingHint missing={missing} id={id + "-missing"} />
        <ErrorList messages={errors} id={id + "-errors"} />
    </div>;
}

function Editor({data, config: {kind, pageTitle, url, submitUrl, generate}}) {
    const [translation] = screens[kind];
    const generating = generate === "true";
    const [config, setConfig] = useState(data);
    const [values, setValues] = useState(() => Object.fromEntries(Object.entries(data.fields).map(([name, field]) => [name, field.value])));
    const [errors, setErrors] = useState({});
    const [result, setResult] = useState("");
    const [optionsError, setOptionsError] = useState("");
    const [busy, setBusy] = useState(false);
    const [loading, setLoading] = useState(false);
    const [revision, setRevision] = useState(0);
    const [weeklyOpen, setWeeklyOpen] = useState(false);
    const summary = useRef(null);
    const sundays = config.sundays[values.financial_year];
    const CardIcon = categoryIcons[values.icon_key] ?? HandHeart;
    const fieldOrder = ["church", ...Object.keys(config.fields).filter(name => name !== "church")];

    async function loadChurch(church) {
        const params = new URLSearchParams(window.location.search);
        params.set("church", church);
        setLoading(true); setOptionsError("");
        try {
            const next = await staffRequest(url + "?" + params);
            setConfig(next);
            setRevision(current => current + 1);
        } catch (error) {setOptionsError(error.message);}
        finally {setLoading(false);}
    }

    function update(name, value) {
        setValues(previous => {
            const next = {...previous, [name]: value};
            if (name === "church") relationships.forEach(field => {if (field in next) next[field] = "";});
            if ("confirm_weekly_amount" in next && ["church", "financial_year", "category", "member", "weekly_amount", "target_amount"].includes(name)) {
                next.confirm_weekly_amount = false;
            }
            return next;
        });
        if (name === "church") loadChurch(value);
    }

    async function save(event) {
        event.preventDefault();
        if (busy || loading || optionsError) return;
        setBusy(true); setErrors({}); setResult("");
        const fields = Object.fromEntries(Object.entries(values).filter(([name]) => !config.fields[name].disabled));
        try {
            const response = await post(submitUrl, {fields});
            if (generating) setResult(response.message);
            else window.location.assign(response.redirect);
        } catch (failure) {
            const messages = failure.result?.errors ?? {__all__: [failure.message]};
            setErrors(messages);
            if (messages.weekly_amount || messages.confirm_weekly_amount) setWeeklyOpen(true);
            requestAnimationFrame(() => summary.current?.focus());
        } finally {setBusy(false);}
    }

    function renderField(name) {
        const field = config.fields[name];
        return field && <FinanceField key={relationships.includes(name) ? name + revision : name}
            name={name} field={field} value={values[name]} update={value => update(name, value)} errors={errors[name]}
            missing={values.church ? config.missing[name] : undefined} />;
    }

    return <form className="standard-form config-editor" onSubmit={save}>
        <h1 className="staff-member-title">{pageTitle}<small lang="sw">{translation}</small></h1>
        <section className="card standard-form-card editor-panel">
            {kind === "categories" && <div className="finance-card-preview">
                <span className="finance-color" style={{color: values.theme_color}}><CardIcon aria-hidden="true" /></span>
                <strong>{values.name_sw || values.name || "Mobile card"}</strong>
            </div>}
            {Object.keys(errors).length > 0 && <div role="alert" tabIndex={-1} ref={summary}>
                {errors.__all__ ? <ErrorList messages={errors.__all__} /> : "Review the fields marked below."}
            </div>}
            {result && <div className="flash-message success" role="status">{result}</div>}
            {optionsError && <div role="alert">{optionsError} <button type="button" className="btn-secondary" onClick={() => loadChurch(values.church)}>Retry</button></div>}
            <fieldset className="member-editor-fields" disabled={busy || loading}>
                <div className="form-grid">
                    {fieldOrder.filter(name => !["weekly_amount", "confirm_weekly_amount"].includes(name)).map(renderField)}
                    {config.fields.weekly_amount && <div className="form-field form-field-wide finance-weekly">
                        <details open={weeklyOpen} onToggle={event => setWeeklyOpen(event.currentTarget.open)}>
                            <summary>Weekly pledge <span className="field-translation" lang="sw">Ahadi ya kila Jumapili</span></summary>
                            {renderField("weekly_amount")}
                            {sundays > 0 && values.weekly_amount !== "" && <p role="status">
                                TZS {money.format(Number(values.weekly_amount) * sundays)} per year ({sundays} Sundays)
                            </p>}
                            {renderField("confirm_weekly_amount")}
                        </details>
                    </div>}
                </div>
            </fieldset>
        </section>
        <div className="form-actions config-editor-actions">
            <a className="btn-secondary" href={config.cancel_url}>{generating && result ? "Back to Weeks" : "Cancel · Ghairi"}</a>
            <button className="btn-primary" type="submit" disabled={busy || loading || Boolean(optionsError)}>
                <BusyIcon busy={busy} icon={generating ? CalendarPlus : Save} />
                {busy ? "Saving…" : generating ? "Generate Weeks" : "Save Changes"}
            </button>
        </div>
    </form>;
}

export function Finance({config, search, session}) {
    const {kind, pageTitle, url, submitUrl} = config;
    const dataUrl = url + search;
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    async function load(options) {
        const result = await staffRequest(dataUrl, options);
        if (!options?.signal?.aborted) setData(result);
    }
    useEffect(() => {
        const controller = new AbortController();
        load({signal: controller.signal}).catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt, dataUrl]);
    if (!data) return <div className="staff-bootstrap" role={error ? "alert" : "status"}>
        {error || "Loading…"} {error && <button className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>}
    </div>;
    return submitUrl ? <Editor data={data} config={config} />
        : <Directory {...{data, kind, pageTitle, search}} workspace={session.workspace} refresh={load} />;
}
