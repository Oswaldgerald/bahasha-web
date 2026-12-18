import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {
    ArrowRight, ArrowUpRight, CalendarCheck2, CalendarClock, CalendarRange,
    ChartNoAxesCombined, Clock, Gauge, Goal, HandCoins, Landmark, Plus,
    UserCheck, UsersRound, WalletCards,
} from "lucide-react";
import {StaffShell} from "./shell";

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

function Metrics({data}) {
    const metrics = [
        ["blue", Landmark, "Total Churches", "total_churches", "Registered congregations"],
        ["violet", UsersRound, "Total Members", "total_members", "All member records"],
        ["green", UserCheck, "Approved Members", "approved_members", "Ready for contributions"],
        ["amber", Clock, "Pending Approvals", "pending_members", "Awaiting review"],
        ["indigo", HandCoins, "Contributions", "total_contributions", "Posted transactions"],
        ["emerald", WalletCards, "Total Collected", "total_contributed", "Posted contribution value", "money"],
        ["cyan", Goal, "Annual Target", "total_target", "Combined member targets", "money"],
        ["purple", Gauge, "Overall Completion", "overall_completion", "Target progress", "percent"],
    ];
    return <section className="dashboard-grid" aria-label="System overview">
        {metrics.map(([tone, Icon, label, field, context, kind]) => <article key={field} className={`metric-card metric-card-${tone}`}>
            <div className="metric-card-heading"><span className="metric-icon"><Icon aria-hidden="true" /></span>
                <span className="metric-label">{label}</span>
            </div>
            <strong className={`metric-value${kind === "money" ? " metric-money" : ""}`}>
                {kind === "money" && <small>TZS </small>}{numbers.format(data[field])}{kind === "percent" && "%"}
            </strong>
            {kind === "percent" ? <div className="metric-progress"><Progress value={data[field]} /><span>{context}</span></div>
                : <span className="metric-context">{context}</span>}
        </article>)}
    </section>;
}

function ActivePeriod({data, session}) {
    const week = data.active_week;
    return <section className="card dashboard-period" aria-labelledby="active-period-title">
        <div className="period-heading">
            <span className="period-heading-icon"><CalendarClock aria-hidden="true" /></span>
            <div><h2 id="active-period-title">Active Period</h2><p>Current contribution reporting window</p></div>
        </div>
        <div className="period-details">
            <div className="period-item"><CalendarRange aria-hidden="true" />
                <span><small>Financial Year</small><strong>{data.active_year ?? "Not configured"}</strong></span>
            </div>
            <div className="period-item"><CalendarCheck2 aria-hidden="true" />
                <span><small>Active Week</small><strong>{week ? `Week ${week.week_number} · ${dates.format(new Date(week.sunday_date))}` : "No active week"}</strong></span>
            </div>
        </div>
        {session.capabilities.finance_management && <a href={session.urls.weeks} className="period-link">
            Manage periods <ArrowRight aria-hidden="true" />
        </a>}
    </section>;
}

function CategoryPerformance({items, session}) {
    return <section className="card table-card dashboard-performance" aria-labelledby="category-performance-title">
        <div className="performance-heading">
            <div><h2 id="category-performance-title">Category Performance</h2><p>Target achievement by contribution category</p></div>
            {session.capabilities.finance_management && <a href={session.urls.targets} className="section-link">
                View annual targets <ArrowUpRight aria-hidden="true" />
            </a>}
        </div>
        <div className="dashboard-table-wrap" role="region" aria-labelledby="category-performance-title" tabIndex={0}>
            <table className={`data-table dashboard-table${items.length ? "" : " is-empty"}`}>
                <thead><tr><th scope="col">Category</th><th scope="col" className="numeric-column">Target (TZS)</th>
                    <th scope="col" className="numeric-column">Collected (TZS)</th>
                    <th scope="col" className="numeric-column">Remaining (TZS)</th><th scope="col">Completion</th></tr></thead>
                <tbody>{items.length ? items.map(item => <tr key={item.category}>
                    <td><strong>{item.category}</strong></td>
                    <td className="numeric-column">{numbers.format(item.total_target)}</td>
                    <td className="numeric-column collected-value">{numbers.format(item.total_contributed)}</td>
                    <td className="numeric-column">{numbers.format(item.total_remaining)}</td>
                    <td className="completion-cell"><div className="completion-label">
                        <strong>{numbers.format(item.completion_percentage)}%</strong><span>complete</span>
                    </div><Progress value={item.completion_percentage} /></td>
                </tr>) : <tr><td colSpan={5} className="empty-state dashboard-empty-state">
                    <strong>No category performance yet</strong>
                </td></tr>}</tbody>
            </table>
        </div>
    </section>;
}

function RecentActivity({data, session}) {
    return <div className="staff-activity">
        <section className="card" aria-labelledby="staff-recent-contributions">
            <div className="staff-activity-heading"><h2 id="staff-recent-contributions">Recent Contributions</h2></div>
            {data.recent_contributions.length ? <ul className="staff-activity-list">
                {data.recent_contributions.map((row, index) => <li key={index}><div>
                    <strong>{row.category}</strong><time dateTime={row.contribution_date}>{dates.format(new Date(row.contribution_date))}</time>
                </div><strong>TZS {numbers.format(row.amount)}</strong></li>)}
            </ul> : <p className="staff-activity-empty">No posted contributions yet.</p>}
        </section>
        {session.capabilities.finance_management && <section className="card" aria-labelledby="staff-recent-uploads">
            <div className="staff-activity-heading"><h2 id="staff-recent-uploads">Recent Uploads</h2>
                <a className="section-link" href={session.urls.uploads}>Upload history <ArrowUpRight aria-hidden="true" /></a>
            </div>
            {data.recent_uploads.length ? <ul className="staff-activity-list">
                {data.recent_uploads.map((row, index) => <li key={index}><div>
                    <strong>{row.file_name}</strong><time dateTime={row.uploaded_at}>{dates.format(new Date(row.uploaded_at))}</time>
                </div><span>{row.status}</span></li>)}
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
        {data ? <>
            <div className="dashboard-toolbar"><div className="dashboard-actions">
                {session.capabilities.reports && <a href={session.urls.report} className="btn-secondary">
                    <ChartNoAxesCombined aria-hidden="true" /> View Report
                </a>}
                {session.capabilities.finance_management && <a href={session.urls.record_contribution} className="btn-primary">
                    <Plus aria-hidden="true" /> Record Contribution
                </a>}
            </div></div>
            <Metrics data={data} />
            <ActivePeriod data={data} session={session} />
            <CategoryPerformance items={data.category_performance} session={session} />
            <RecentActivity data={data} session={session} />
        </> : pending}
    </StaffShell>;
}

createRoot(root).render(<Dashboard />);
