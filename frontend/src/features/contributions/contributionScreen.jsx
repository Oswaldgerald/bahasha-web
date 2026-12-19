import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {ArrowLeft, BadgeCheck, ChevronLeft, ChevronRight, Eye, FileUp, HandCoins, History, Search, SquarePen} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {ContributionEditor, ContributionField} from "./contributionEditor";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";
import {StaffShell} from "../../layouts/shell";

const root = document.getElementById("staff-root");
const {mode, pageTitle, sessionUrl, url, submitUrl, workspace} = root.dataset;
const current = mode === "edit" ? "manual" : mode === "detail" ? "uploads" : mode;
const tabs = [
    ["records", "Contributions", "Sadaka zilizorekodiwa", HandCoins],
    ["manual", "Record payment", "Weka sadaka", SquarePen],
    ["upload", "Upload Excel", "Pakia faili", FileUp],
    ["uploads", "Upload history", "Historia ya upakiaji", History],
];
const money = new Intl.NumberFormat("en-TZ", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const calendar = new Intl.DateTimeFormat("en-TZ", {dateStyle: "medium", timeZone: "Africa/Dar_es_Salaam"});
const clock = new Intl.DateTimeFormat("en-TZ", {dateStyle: "medium", timeStyle: "short", timeZone: "Africa/Dar_es_Salaam"});
const tabUrl = tab => workspace + "?tab=" + tab;

function Pager({data, parameter}) {
    if (data.pages <= 1) return null;
    function href(page) {
        const params = new URLSearchParams(window.location.search);
        params.set(parameter, page);
        return "?" + params;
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

function Status({code, label}) {
    const tone = ["POSTED", "VALID"].includes(code) ? "success" : ["FAILED", "REVERSED", "INVALID"].includes(code) ? "danger" : "info";
    return <span className={`status-badge is-${tone}`}>{label}</span>;
}

function Table({title, columns, data, rows, empty, parameter}) {
    return <section className="card list-table-card" aria-label={title}>
        <div className="table-scroll"><table className={`data-table list-table responsive-table${rows.length ? "" : " is-empty"}`}>
            <thead><tr>{columns.map(label => <th scope="col" key={label} className={label === "Actions" ? "table-actions-heading" : undefined}>{label}</th>)}</tr></thead>
            <tbody>{rows.length ? rows.map(([key, cells]) => <tr key={key}>{cells.map((value, index) =>
                <td key={columns[index]} data-label={columns[index]} className={index === 0 ? "table-primary" : undefined}>{value}</td>)}</tr>)
                : <tr><td className="table-empty" colSpan={columns.length}><strong>{empty}</strong></td></tr>}</tbody>
        </table></div>
        <Pager data={data} parameter={parameter} />
    </section>;
}

function Records({data}) {
    const [values, setValues] = useState(() => Object.fromEntries(Object.entries(data.fields).map(([key, field]) => [key, field.value])));
    const [weekSpec, setWeekSpec] = useState(data.fields.contribution_week);
    const [revision, setRevision] = useState(0);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const filtered = Object.values(data.fields).some(field => field.value);
    async function update(name, value) {
        setValues(previous => ({...previous, [name]: value, ...(name === "financial_year" ? {contribution_week: ""} : {})}));
        if (name !== "financial_year") return;
        setBusy(true); setError("");
        try {
            const updated = await staffRequest(url + "?" + new URLSearchParams({financial_year: value}));
            setWeekSpec(updated.fields.contribution_week);
            setRevision(previous => previous + 1);
        } catch (failure) {setError(failure.message);}
        finally {setBusy(false);}
    }
    return <>
        <div className="workspace-panel-heading"><div><h2>Recorded Contributions</h2><p lang="sw">Sadaka zilizorekodiwa</p></div>
            <span className="workspace-result-count">{data.count} records</span></div>
        <form className="config-filters" method="get" action={workspace} role="search" aria-label="Filter contributions">
            <input type="hidden" name="tab" value="records" />
            {Object.entries(data.fields).map(([name, field]) => <ContributionField key={name === "contribution_week" ? name + revision : name}
                name={name} field={name === "contribution_week" ? weekSpec : field} value={values[name]}
                errors={data.filter_errors[name]} onChange={value => update(name, value)} />)}
            <div className="config-filter-actions"><button className="btn-primary" disabled={busy || Boolean(error)}><Search aria-hidden="true" /> Apply filters</button>
                {filtered && <a href={tabUrl("records")} className="btn-secondary">Reset</a>}</div>
        </form>
        {error && <div className="flash-message error" role="alert">{error} <button type="button" className="btn-secondary"
            onClick={() => update("financial_year", values.financial_year)}>Retry week options</button></div>}
        <Table title="Recorded contributions" columns={["Member", "Date", "Week", "Category", "Amount", "Source", "Status", "Actions"]}
            data={data} empty="No contributions found" parameter="contribution_page" rows={data.items.map(item => [item.id, [
                <><strong>{item.member}</strong><small>{item.bahasha_number}</small></>,
                calendar.format(new Date(item.date)), `Week ${item.week}`, item.category, money.format(item.amount), item.source,
                <Status code={item.status} label={item.status_label} />,
                item.edit_url ? <div className="table-actions"><a className="icon-action" href={item.edit_url} aria-label={`Edit contribution for ${item.member}`}
                    title="Edit contribution"><SquarePen aria-hidden="true" /></a></div> : "—",
            ]])} />
    </>;
}

function UploadHistory({data, scoped}) {
    return <>
        <div className="workspace-panel-heading"><div><h2>Upload History</h2><p lang="sw">Historia ya mafaili ya sadaka</p></div></div>
        <section className="upload-summary" aria-label="Upload summary">
            <div className="upload-summary-item"><span><small>Upload batches</small><strong>{data.count}</strong></span></div>
            <div className="upload-summary-item"><span><small>Total amount</small><strong>TZS {money.format(data.amount)}</strong></span></div>
        </section>
        <Table title="Contribution upload history" columns={["Reference", ...(!scoped ? ["Church"] : []), "Period", "Category", "Uploaded By", "Amount", "Status", "Actions"]}
            data={data} empty="No contribution uploads" parameter="upload_page" rows={data.items.map(item => [item.id, [
                <><strong>{item.reference}</strong><small>{clock.format(new Date(item.uploaded_at))}</small></>,
                ...(!scoped ? [item.church] : []), `${item.year} · Week ${item.week}`, item.category, item.uploaded_by, money.format(item.amount),
                <Status code={item.status} label={item.status_label} />,
                <div className="table-actions"><a className="icon-action" href={item.detail_url} title="View upload"
                    aria-label={`View upload ${item.reference}`}><Eye aria-hidden="true" /></a></div>,
            ]])} />
    </>;
}

function UploadDetail({data, refresh}) {
    const [busy, setBusy] = useState(false);
    const [notice, setNotice] = useState(null);
    const item = data.upload;
    async function approve() {
        if (busy || !window.confirm(`Post contributions from batch ${item.reference}?`)) return;
        setBusy(true); setNotice(null);
        try {
            await staffRequest(item.approve_url, {method: "POST", headers: {"X-CSRFToken": csrfToken()}});
            setNotice({text: "Upload approved and contributions posted."});
            await refresh();
        } catch (failure) {setNotice({error: true, text: failure.message});}
        finally {setBusy(false);}
    }
    const details = [
        ["File", item.filename], ["Church", item.church], ["Financial Year", item.year], ["Week", `Week ${item.week}`],
        ["Category", item.category], ["Uploaded By", item.uploaded_by], ["Total Amount", "TZS " + money.format(item.amount)],
        ...(data.failed_rows ? [["Failed Rows", data.failed_rows]] : []),
        ...(item.approved_at ? [["Approved By", item.approved_by || "System"], ["Approved On", clock.format(new Date(item.approved_at))]] : []),
    ];
    return <>
        <div className="list-toolbar"><a className="btn-secondary" href={tabUrl("uploads")}><ArrowLeft aria-hidden="true" /> All Uploads</a>
            {item.approve_url && <button type="button" className="btn-primary" disabled={busy} onClick={approve}><BusyIcon busy={busy} icon={BadgeCheck} />
                {busy ? "Posting…" : "Approve Contributions"}</button>}</div>
        {notice && <div className={`flash-message ${notice.error ? "error" : "success"}`} role={notice.error ? "alert" : "status"}>{notice.text}</div>}
        <section className="card contribution-upload-detail">
            <div className="upload-detail-heading"><div><small>Contribution batch</small><h2>{item.reference}</h2></div>
                <Status code={item.status} label={item.status_label} /></div>
            <dl className="upload-detail-grid">{details.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
        </section>
        <section className="upload-rows-section"><h2 className="staff-member-title">Validation Preview <small lang="sw">Matokeo ya uhakiki</small></h2>
            <Table title="Validation preview" columns={["Row", "Bahasha Number", "Amount", "Msharika", "Validation", "Error"]}
                data={data} empty="No validation results" parameter="row_page" rows={data.items.map(row => [row.number, [
                    row.number, row.bahasha_number || "—", money.format(row.amount), row.member || "Not matched",
                    <Status code={row.valid ? "VALID" : "INVALID"} label={row.valid ? "Valid" : "Invalid"} />, row.error || "—",
                ]])} />
        </section>
    </>;
}

function ContributionScreen() {
    const [state, setState] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    async function load(options) {
        const [session, data] = await Promise.all([staffRequest(sessionUrl, options),
            staffRequest(url + (submitUrl ? "" : window.location.search), options)]);
        if (!options?.signal?.aborted) setState({session, data});
    }
    useEffect(() => {
        const controller = new AbortController();
        load({signal: controller.signal}).catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt]);
    if (!state) return <main className="staff-bootstrap" role={error ? "alert" : "status"}>{error || "Loading…"}
        {error && <button type="button" className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>}
    </main>;
    const {session, data} = state;
    return <StaffShell session={session} page={{key: "web_contributions", icon: "hand-coins", title: pageTitle}}>
        <section className="contribution-workspace" aria-label="Contributions workspace">
            <nav className="workspace-tabs" aria-label="Contribution workspace views">
                {tabs.map(([key, title, sw, Icon]) => <a key={key} href={tabUrl(key)} className={current === key ? "is-active" : undefined}
                    aria-current={current === key ? "page" : undefined}>
                    <span className="workspace-tab-icon"><Icon aria-hidden="true" /></span><span><strong>{title}</strong><small lang="sw">{sw}</small></span>
                </a>)}
            </nav>
            <div className="workspace-panel contribution-react-panel">
                {mode === "records" ? <Records data={data} /> : mode === "uploads" ? <UploadHistory data={data} scoped={Boolean(session.workspace)} />
                    : mode === "detail" ? <UploadDetail data={data} refresh={load} />
                    : <ContributionEditor data={data} url={url} submit={submitUrl} mode={mode} />}
            </div>
        </section>
    </StaffShell>;
}

createRoot(root).render(<ContributionScreen />);
