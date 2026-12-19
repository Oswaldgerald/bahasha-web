import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {
    ArrowRight, ArrowUpRight, CalendarCheck2, CalendarClock, CalendarRange,
    ChartNoAxesCombined, Clock, FileSpreadsheet, HandCoins, Landmark, Plus,
    UserCheck, UsersRound,
} from "lucide-react";
import {StaffShell} from "../../layouts/shell";

const page = {key: "dashboard", title: "Dashboard", icon: "layout-dashboard"};
const root = document.getElementById("staff-root");
const numbers = new Intl.NumberFormat("en-TZ", {maximumFractionDigits: 2});
const dates = new Intl.DateTimeFormat("en-TZ", {
    dateStyle: "medium", timeZone: "Africa/Dar_es_Salaam",
});

function Progress({value}) {
    const width = Math.min(100, Math.max(0, Number(value)));
    return <div className="progress-track" aria-hidden="true">
        <div className="progress-bar" style={{width: `${width}%`}} />
    </div>;
}

function Metrics({data, session}) {
    const approvals = session.navigation.flatMap(group => group.links)
        .find(link => link.key === "web_member_approvals")?.href;
    const metrics = [
        [UsersRound, "Total members", "total_members"],
        [UserCheck, "Approved members", "approved_members"],
        [Clock, "Pending approvals", "pending_members", approvals],
        [Landmark, "Total churches", "total_churches"],
    ];
    return <section className="overview-metrics" aria-label="Church and member totals">
        {metrics.map(([Icon, label, field, href]) => {
            const Tag = href ? "a" : "div";
            return <Tag key={field} href={href} className="overview-metric"
                data-attention={field === "pending_members" && data[field] > 0 ? "" : undefined}>
                <span className="overview-metric-icon"><Icon aria-hidden="true" /></span>
                <span className="overview-metric-copy"><span>{label}</span><strong>{numbers.format(data[field])}</strong></span>
                {href && <ArrowUpRight className="overview-metric-link" aria-hidden="true" />}
            </Tag>;
        })}
    </section>;
}

function yearLabel({active_years: years}) {
    if (!years.length) return "No active financial year";
    if (years.length === 1) return `Financial year ${years[0]}`;
    return `Each church's active year (${years.join(", ")})`;
}

function weekLabel(weeks) {
    if (!weeks.length) return "No active week";
    if (weeks.length > 1) return "Varies by church";
    return `Week ${weeks[0].week_number} · ${dates.format(new Date(weeks[0].sunday_date))}`;
}

function postedLabel({total_contributions: count, total_opening: opening}) {
    const posted = `${numbers.format(count)} posted ${count === 1 ? "contribution" : "contributions"}`;
    return Number(opening) > 0 ? `${posted}, plus TZS ${numbers.format(opening)} in opening balances` : posted;
}

function missingYearLabel(count) {
    return `${numbers.format(count)} ${count === 1 ? "church has" : "churches have"} no active financial year and ${count === 1 ? "is" : "are"} not included.`;
}

function CollectionSummary({data}) {
    const hasTarget = Number(data.total_target) > 0;
    return <section className="overview-collections" aria-labelledby="overview-collections-title">
        <h2 id="overview-collections-title"><HandCoins aria-hidden="true" /> Collection summary</h2>
        <p>{yearLabel(data)}</p>
        <div className="overview-collection-numbers">
            <div><span>Total collected</span><strong><small>TZS</small> {numbers.format(data.total_contributed)}</strong></div>
            <div><span>Annual target</span><strong><small>TZS</small> {numbers.format(data.total_target)}</strong></div>
        </div>
        <div className="overview-collection-progress">
            <div><span>{hasTarget ? "Target completion" : "No annual target set"}</span>
                {hasTarget && <strong>{numbers.format(data.overall_completion)}%</strong>}</div>
            {hasTarget && <Progress value={data.overall_completion} />}
        </div>
        <p>{postedLabel(data)}</p>
        {data.churches_without_year > 0 && <p>{missingYearLabel(data.churches_without_year)}</p>}
    </section>;
}

function ActivePeriod({data, session}) {
    return <section className="overview-period" aria-labelledby="active-period-title">
        <div className="period-heading">
            <span className="period-heading-icon"><CalendarClock aria-hidden="true" /></span>
            <h2 id="active-period-title">Active period</h2>
        </div>
        <div className="period-details">
            <div className="period-item"><CalendarRange aria-hidden="true" />
                <span><small>Financial Year</small><strong>{data.active_years.join(", ") || "Not configured"}</strong></span>
            </div>
            <div className="period-item"><CalendarCheck2 aria-hidden="true" />
                <span><small>Active Week</small><strong>{weekLabel(data.active_weeks)}</strong></span>
            </div>
        </div>
        {session.capabilities.finance_management && <a href={session.urls.weeks} className="period-link">
            Manage periods <ArrowRight aria-hidden="true" />
        </a>}
    </section>;
}

function CategoryPerformance({data, session}) {
    const items = data.category_performance;
    return <section className="card table-card dashboard-performance" aria-labelledby="category-performance-title">
        <div className="performance-heading">
            <div><h2 id="category-performance-title">Category performance</h2><p>Collected against annual targets · {yearLabel(data)}</p></div>
            {session.capabilities.finance_management && <a href={session.urls.targets} className="section-link">
                View annual targets <ArrowUpRight aria-hidden="true" />
            </a>}
        </div>
        <div className="dashboard-table-wrap" role="region" aria-labelledby="category-performance-title" tabIndex={0}>
            <table className={`data-table dashboard-table${items.length ? " responsive-table" : " is-empty"}`}>
                <thead><tr><th scope="col">Category</th><th scope="col" className="numeric-column">Target (TZS)</th>
                    <th scope="col" className="numeric-column">Collected (TZS)</th>
                    <th scope="col" className="numeric-column">Remaining (TZS)</th><th scope="col">Completion</th></tr></thead>
                <tbody>{items.length ? items.map(item => <tr key={item.category}>
                    <td data-label="Category"><strong>{item.category}</strong></td>
                    <td data-label="Target (TZS)" className="numeric-column">{numbers.format(item.total_target)}</td>
                    <td data-label="Collected (TZS)" className="numeric-column collected-value">{numbers.format(item.total_contributed)}</td>
                    <td data-label="Remaining (TZS)" className="numeric-column">{numbers.format(item.total_remaining)}</td>
                    <td data-label="Completion" className="completion-cell"><div><div className="completion-label">
                        <strong>{numbers.format(item.completion_percentage)}%</strong><span>complete</span>
                    </div><Progress value={item.completion_percentage} /></div></td>
                </tr>) : <tr><td colSpan={5} className="empty-state dashboard-empty-state">
                    <ChartNoAxesCombined aria-hidden="true" /><strong>No annual targets yet</strong>
                </td></tr>}</tbody>
            </table>
        </div>
    </section>;
}

function RecentActivity({data, session}) {
    return <div className="staff-activity">
        <section className="card" aria-labelledby="staff-recent-contributions">
            <div className="staff-activity-heading"><h2 id="staff-recent-contributions"><HandCoins aria-hidden="true" /> Recent contributions</h2><small>All years</small></div>
            {data.recent_contributions.length ? <ul className="staff-activity-list">
                {data.recent_contributions.map((row, index) => <li key={index}><div>
                    <strong>{row.category}</strong><time dateTime={row.contribution_date}>{dates.format(new Date(row.contribution_date))}</time>
                </div><strong>TZS {numbers.format(row.amount)}</strong></li>)}
            </ul> : <p className="staff-activity-empty">No posted contributions yet.</p>}
        </section>
        {session.capabilities.finance_management && <section className="card" aria-labelledby="staff-recent-uploads">
            <div className="staff-activity-heading"><h2 id="staff-recent-uploads"><FileSpreadsheet aria-hidden="true" /> Recent uploads</h2>
                <a className="section-link" href={session.urls.uploads}>Upload history <ArrowUpRight aria-hidden="true" /></a>
            </div>
            {data.recent_uploads.length ? <ul className="staff-activity-list">
                {data.recent_uploads.map((row, index) => <li key={index}><div>
                    <strong>{row.file_name}</strong><time dateTime={row.uploaded_at}>{dates.format(new Date(row.uploaded_at))}</time>
                </div><span className="overview-upload-status">{row.status}</span></li>)}
            </ul> : <p className="staff-activity-empty">No contribution uploads yet.</p>}
        </section>}
    </div>;
}

async function readApi(url, signal) {
    const response = await fetch(url, {headers: {Accept: "application/json"}, signal});
    if (!response.ok) {
        throw Object.assign(new Error("Dashboard request failed"), {status: response.status});
    }
    return response.json();
}

function LoadFailure({error, retry}) {
    return <div className="staff-bootstrap" role="alert">
        <h2>{error.status === 403 ? "Dashboard access denied" : "Couldn't load the dashboard"}</h2>
        {error.status !== 403 && <button className="btn-secondary" type="button" onClick={retry}>Try again</button>}
        <a href={root.dataset.loginUrl}>Back to sign in</a>
    </div>;
}

function Dashboard() {
    const [session, setSession] = useState(null);
    const [data, setData] = useState(null);
    const [error, setError] = useState(null);
    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        const controller = new AbortController();
        const {signal} = controller;
        Promise.all([
            readApi(root.dataset.sessionUrl, signal).then(value => {if (!signal.aborted) setSession(value);}),
            readApi(root.dataset.dashboardUrl, signal),
        ]).then(([, value]) => {
            if (!signal.aborted) setData(value);
        }).catch(failure => {
            if (signal.aborted) return;
            if (failure.status === 401) window.location.assign(root.dataset.loginUrl);
            else setError(failure);
        });
        return () => controller.abort();
    }, [attempt]);

    const pending = error ? <LoadFailure error={error} retry={() => {setError(null); setAttempt(attempt + 1);}} />
        : <div className="staff-bootstrap" role="status">Loading dashboard&hellip;</div>;
    if (!session) return <main>{pending}</main>;
    return <StaffShell session={session} page={page}>
        {data ? <div className="dashboard-overview">
            <div className="overview-toolbar">
                <div><h1>Workspace overview</h1><p>{session.workspace?.name ?? (session.capabilities.system_admin ? "All churches" : "Church workspace")}</p></div>
                <div className="dashboard-actions">
                {session.capabilities.reports && <a href={session.urls.report} className="btn-secondary">
                    <ChartNoAxesCombined aria-hidden="true" /> View Report
                </a>}
                {session.capabilities.finance_management && <a href={session.urls.record_contribution} className="btn-primary">
                    <Plus aria-hidden="true" /> Record Contribution
                </a>}
            </div></div>
            <div className="overview-summary">
                <CollectionSummary data={data} />
                <ActivePeriod data={data} session={session} />
            </div>
            <Metrics data={data} session={session} />
            <CategoryPerformance data={data} session={session} />
            <RecentActivity data={data} session={session} />
        </div> : pending}
    </StaffShell>;
}

createRoot(root).render(<Dashboard />);
