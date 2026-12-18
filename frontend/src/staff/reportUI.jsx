import React, {useEffect, useRef} from "react";
import {ChevronLeft, ChevronRight} from "lucide-react";

const money = new Intl.NumberFormat("en-TZ", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const dates = new Intl.DateTimeFormat("en-TZ", {dateStyle: "medium", timeZone: "Africa/Dar_es_Salaam"});
const times = new Intl.DateTimeFormat("en-TZ", {dateStyle: "medium", timeStyle: "short", timeZone: "Africa/Dar_es_Salaam"});
export const tzs = value => "TZS " + money.format(value);
export const date = value => dates.format(new Date(value));
export const stamp = value => value ? times.format(new Date(value)) : "—";
export const filters = new URLSearchParams(window.location.search);

export function Select({options, initial = "", searchable = false, ...props}) {
    const ref = useRef(null);
    useEffect(() => {
        if (!searchable || !window.Choices) return;
        const instance = new window.Choices(ref.current, {allowHTML: false, shouldSort: false, itemSelectText: "",
            labelId: props.id + "-label", searchPlaceholderValue: "Search / Tafuta"});
        return () => instance.destroy();
    }, [props.id, searchable]);
    return <select ref={ref} {...props} defaultValue={initial}>
        {options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>;
}

export function FieldSelect({name, label, sw, choices, initial, searchable = true, required, onChange, errorId}) {
    const id = "reporting-" + name;
    return <div className="form-field">
        <label id={id + "-label"} htmlFor={id}>{label} <small className="field-translation" lang="sw">{sw}</small></label>
        <Select id={id} name={name} required={required} options={choices} initial={initial} searchable={searchable}
            onChange={onChange} aria-invalid={Boolean(errorId)} aria-describedby={errorId} />
    </div>;
}

function Pagination({data}) {
    if (data.pages <= 1) return null;
    function href(page) {
        const params = new URLSearchParams(filters);
        params.set("page", page);
        return "?" + params;
    }
    return <nav className="list-pagination no-print" aria-label="Pagination">
        <span>Showing {data.start}–{data.end} of {data.count}</span>
        <div className="pagination-controls">
            {data.page > 1 && <a className="pagination-arrow" href={href(data.page - 1)} aria-label="Previous page"><ChevronLeft aria-hidden="true" /></a>}
            <span>Page {data.page} of {data.pages}</span>
            {data.page < data.pages && <a className="pagination-arrow" href={href(data.page + 1)} aria-label="Next page"><ChevronRight aria-hidden="true" /></a>}
        </div>
    </nav>;
}

export function Table({title, columns, rows, empty, data, report = false, totals}) {
    return <section className={`card ${report ? "report-results-card" : "list-table-card"}`} aria-label={title}>
        {report && <div className="report-results-heading"><h2>{title}</h2>
            <span className="report-result-count">{rows.length} {rows.length === 1 ? "record" : "records"}</span></div>}
        <div className="table-scroll"><table className={`data-table list-table responsive-table${report ? " report-table" : ""}${rows.length ? "" : " is-empty"}`}>
            <thead><tr>{columns.map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>{rows.length ? rows.map(([key, values]) => <tr key={key}>{values.map((value, index) => <td key={columns[index]}
                data-label={columns[index]} className={index === 0 ? "table-primary" : undefined}>{value}</td>)}</tr>)
                : <tr><td colSpan={columns.length} className="table-empty"><strong>{empty}</strong></td></tr>}</tbody>
            {totals && <tfoot><tr className="report-total-row">{totals.map((value, index) =>
                <td key={columns[index]} data-label={columns[index]}>{value}</td>)}</tr></tfoot>}
        </table></div>
        {data && <Pagination data={data} />}
    </section>;
}
