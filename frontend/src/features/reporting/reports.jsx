import React from "react";
import {FileSearch, Printer, RotateCcw} from "lucide-react";
import {date, FieldSelect, Table, tzs} from "./reportUI";

function choice(items, empty) {
    return [["", empty], ...items.map(item => [String(item.id), item.label])];
}

export function Progress({value}) {
    const percent = Number(value);
    const width = Math.min(100, Math.max(0, percent));
    return <><strong className="report-percentage">{percent}%</strong>
        <div className="progress-track" aria-hidden="true"><div className="progress-bar" style={{width: width + "%"}} /></div></>;
}

function ReportFilters({data, mode, filters}) {
    const summary = mode === "summary";
    const name = mode === "statement" ? "member" : "week";
    return <form className="card report-filter-card no-print" method="get" aria-label="Report filters">
        <div className="form-grid report-filter-grid report-filter-grid-three">
            {summary ? <>
                {data.churches.length > 0 && <FieldSelect name="church" label="Church" sw="Kanisa"
                    choices={choice(data.churches, "All Churches")} initial={filters.get("church") ?? ""}
                    onChange={event => {
                        const params = new URLSearchParams();
                        if (event.target.value) params.set("church", event.target.value);
                        window.location.assign(window.location.pathname + (params.size ? "?" + params : ""));
                    }} />}
                <FieldSelect name="financial_year" label="Financial Year" sw="Mwaka wa fedha"
                    choices={choice(data.years, "All Years")} initial={filters.get("financial_year") ?? ""} />
                <FieldSelect name="category" label="Category" sw="Aina ya sadaka"
                    choices={choice(data.categories, "All Categories")} initial={filters.get("category") ?? ""} />
            </> : <FieldSelect name={name} label={name === "member" ? "Member" : "Contribution Week"}
                sw={name === "member" ? "Msharika" : "Wiki ya sadaka"}
                choices={choice(name === "member" ? data.members : data.weeks, name === "member" ? "Select a member" : "Select a contribution week")}
                initial={filters.get(name) ?? ""} required />}
        </div>
        <div className="report-filter-actions">
            {filters.size > 0 && <a className="btn-secondary" href={window.location.pathname}><RotateCcw aria-hidden="true" /> Reset</a>}
            <button className="btn-primary"><FileSearch aria-hidden="true" /> {summary ? "Apply Filters" : mode === "statement" ? "View Statement" : "View Report"}</button>
        </div>
    </form>;
}

function Summary({data}) {
    return <Table title="Category Performance" report empty="No contribution summary" columns={["Category", "Total Target", "Total Contributed", "Remaining", "Completion"]}
        rows={data.items.map(row => [row.id, [row.category, tzs(row.target), tzs(row.contributed), tzs(row.remaining), <Progress value={row.completion} />]])} />;
}

function Statement({data}) {
    const member = data.member;
    if (!member) return <div className="report-prompt"><strong>Select a member to view their statement</strong></div>;
    return <>
        <section className="card report-profile-card" aria-label="Member details">
            <div className="report-profile-heading"><span aria-hidden="true">{member.name.slice(0, 1).toUpperCase()}</span>
                <div><h2>{member.name}</h2><p>Bahasha {member.bahasha_number}</p></div>
                <strong className="report-profile-total">{tzs(data.total)}<small>Total contributed{Number(data.opening) > 0 && `, including ${tzs(data.opening)} opening`}</small></strong>
            </div>
            <dl className="report-detail-grid"><div><dt>Phone</dt><dd>{member.phone}</dd></div>
                <div><dt>Church</dt><dd>{member.church}</dd></div><div><dt>Jumuiya</dt><dd>{member.jumuiya || "Not assigned"}</dd></div></dl>
        </section>
        <Table title="Annual Targets" report empty="No annual targets" columns={["Year", "Category", "Target", "Contributed", "Remaining", "Completion"]}
            rows={data.targets.map(row => [row.id, [row.year, row.category, tzs(row.target), tzs(row.contributed), tzs(row.remaining), <Progress value={row.completion} />]])} />
        <Table title="Contribution History" report empty="No posted contributions" columns={["Date", "Year", "Week", "Category", "Amount", "Source"]}
            rows={data.contributions.map(row => [row.id, [date(row.date), row.year, `Week ${row.week}`, row.category, tzs(row.amount), row.source]])} />
    </>;
}

function Weekly({data}) {
    if (!data.week) return <div className="report-prompt"><strong>Select a contribution week to view collections</strong></div>;
    const week = data.week;
    return <>
        <section className="report-metric-grid" aria-label="Selected week summary">
            <div className="report-metric"><div><small>Church</small><strong>{week.church}</strong></div></div>
            <div className="report-metric"><div><small>{`Week ${week.number} · ${week.year}`}</small><strong>{date(week.sunday)}</strong></div></div>
            <div className="report-metric report-metric-emphasis"><div><small>Total Collected</small><strong>{tzs(data.total)}</strong></div></div>
        </section>
        <Table title="Collection by Category" report empty="No posted contributions" columns={["Category", "Amount Collected"]}
            rows={data.items.map(row => [row.id, [row.category, tzs(row.amount)]])} totals={data.items.length ? ["Grand Total", tzs(data.total)] : null} />
    </>;
}

function reportContext(data, session, filters) {
    const parts = [];
    const church = session.workspace?.name ?? data.churches.find(item => String(item.id) === filters.get("church"))?.label;
    if (church) parts.push(church);
    const year = data.years.find(item => String(item.id) === filters.get("financial_year"))?.label;
    if (year) parts.push(year);
    const category = data.categories.find(item => String(item.id) === filters.get("category"))?.label;
    if (category) parts.push(category);
    return parts.join(" · ");
}

export function Report({data, mode, title, session, search}) {
    const filters = new URLSearchParams(search);
    const printable = mode === "summary" || Boolean(data.member || data.week);
    const context = mode === "summary" ? reportContext(data, session, filters) : "";
    return <section className="report-page reporting-print" aria-labelledby="report-title">
        <header className="report-page-header">
            <div><h1 id="report-title" className="staff-member-title">{title}</h1>{context && <p>{context}</p>}</div>
            <button className="btn-secondary no-print" type="button" disabled={!printable} onClick={() => window.print()}>
                <Printer aria-hidden="true" /> {mode === "statement" ? "Print Statement" : "Print Report"}
            </button>
        </header>
        <ReportFilters data={data} mode={mode} filters={filters} />
        {mode === "summary" ? <Summary data={data} /> : mode === "statement" ? <Statement data={data} /> : <Weekly data={data} />}
    </section>;
}
