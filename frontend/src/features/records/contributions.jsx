import React from "react";
import {Progress} from "../reporting/reports";
import {date, Table, tzs} from "../reporting/reportUI";
import {Status} from "./status";

function YearFilter({years, year}) {
    if (years.length < 2) return null;
    return <form className="config-filters" method="get" aria-label="Filter by year">
        <div className="form-field">
            <label htmlFor="records-year">Year <small className="field-translation" lang="sw">Mwaka</small></label>
            <select id="records-year" name="year" defaultValue={year ?? ""} onChange={event => event.target.form.requestSubmit()}>
                <option value="">All years</option>
                {years.map(item => <option key={item} value={item}>{item}</option>)}
            </select>
        </div>
    </form>;
}

function Summary({data}) {
    const opening = Number(data.opening) > 0 ? ` + ${tzs(data.opening)} opening` : "";
    const transactions = data.posted_count === 1 ? "contribution" : "contributions";
    return <section className="report-metric-grid" aria-label="Contribution totals">
        <div className="report-metric"><div><small>Total contributed</small><strong>{tzs(data.contributed)}</strong>
            <small>{data.posted_count} posted {transactions}{opening}</small></div></div>
        <div className="report-metric"><div><small>Annual targets</small><strong>{tzs(data.target_total)}</strong></div></div>
        <div className="report-metric"><div><small>Remaining</small><strong>{tzs(data.target_remaining)}</strong></div></div>
    </section>;
}

export function Contributions({data}) {
    return <>
        <YearFilter years={data.years} year={data.year} />
        <Summary data={data} />
        <Table title="Annual Targets" report empty="No annual targets"
            columns={["Year", "Category", "Target", "Contributed", "Remaining", "Completion"]}
            rows={data.targets.map(row => [row.id, [
                row.year, row.category, tzs(row.target), tzs(row.contributed), tzs(row.remaining), <Progress value={row.completion} />,
            ]])} />
        <Table title="Contribution History" report data={data} empty="No contributions"
            columns={["Date", "Category", "Week", "Amount", "Source", "Status", "Reference"]}
            rows={data.items.map(row => [row.id, [
                date(row.date), <><strong>{row.category}</strong>{row.remarks && <div><small>{row.remarks}</small></div>}</>,
                `Week ${row.week}, ${row.year}`, tzs(row.amount), row.source,
                <Status value={row.status} label={row.status_label} />, row.reference,
            ]])} />
    </>;
}
