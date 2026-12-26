import React, {useRef, useState} from "react";
import {Download, FileCheck, FileUp, X} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {csvDescriptions} from "./memberFields";
import {Errors} from "./memberEditor";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";

export function MemberCsv({config, submitUrl}) {
    const input = useRef(null);
    const [file, setFile] = useState(null);
    const [busy, setBusy] = useState(false);
    const [dragging, setDragging] = useState(false);
    const [error, setError] = useState([]);
    const [rows, setRows] = useState([]);
    const [result, setResult] = useState(null);

    function select(selected) {
        setRows([]); setResult(null); setError([]); setFile(null);
        if (!selected) return;
        if (!selected.name.toLowerCase().endsWith(".csv") || selected.size > 2 * 1024 * 1024) {
            setError(["Choose a .csv file of 2 MB or less."]);
            input.current.value = "";
        } else setFile(selected);
    }

    async function submit(event) {
        event.preventDefault();
        if (!file || busy) return;
        setBusy(true); setRows([]); setError([]);
        const body = new FormData();
        body.append("file", file);
        try {
            setResult(await staffRequest(submitUrl, {method: "POST", headers: {"X-CSRFToken": csrfToken()}, body}));
            setFile(null); input.current.value = "";
        } catch (failure) {
            setRows(failure.result?.rows ?? []);
            setError(failure.result?.errors?.file ?? (failure.result?.rows?.length ? [] : [failure.message]));
        } finally {setBusy(false);}
    }

    return <>
        <div className="list-toolbar"><h1 className="staff-member-title">Upload Members <small lang="sw">Pakia washarika</small></h1>
            <a className="btn-secondary" href={config.template_url}><Download aria-hidden="true" /> Download Template</a>
        </div>
        <section className="card member-import-panel"><form onSubmit={submit}>
            <label htmlFor="staff-csv" className={`member-csv-dropzone${dragging ? " is-dragging" : ""}`}
                onDragOver={event => {event.preventDefault(); if (!busy) setDragging(true);}}
                onDragLeave={() => setDragging(false)}
                onDrop={event => {event.preventDefault(); setDragging(false); if (!busy) select(event.dataTransfer.files[0]);}}>
                <input ref={input} id="staff-csv" type="file" disabled={busy} accept=".csv,text/csv"
                    onChange={event => select(event.target.files[0])} />
                <span className="member-csv-dropzone-icon"><FileUp aria-hidden="true" /></span>
                <span className="member-csv-dropzone-copy"><strong>Drop your CSV file here</strong><small lang="sw">Buruta faili hapa au chagua faili</small></span>
                <span className="member-csv-browse">Choose CSV</span>
                <span className="member-csv-limits">UTF-8 CSV · Maximum 2 MB · Up to {config.max_rows.toLocaleString()} members</span>
            </label>
            {file && <div className="member-csv-selection" role="status">
                <span className="member-csv-selection-icon"><FileCheck aria-hidden="true" /></span>
                <span className="member-csv-selection-copy"><strong>{file.name}</strong><small>{Math.max(1, Math.ceil(file.size / 1024))} KB</small></span>
                <button type="button" className="member-csv-remove" aria-label="Remove file" disabled={busy}
                    onClick={() => {input.current.value = ""; select(null);}}><X aria-hidden="true" /></button>
            </div>}
            <div role="alert"><Errors messages={error} /></div>
            {result && <p role="status" className="flash-message success">{result.imported_count} members imported successfully.</p>}
            <div className="form-actions member-import-actions">
                <a className="btn-secondary" href={config.directory_url}>{result ? "Back to Washarika" : "Cancel · Ghairi"}</a>
                <button type="submit" className="btn-primary" disabled={busy || !file}><BusyIcon busy={busy} icon={FileUp} /> {busy ? "Uploading…" : "Upload Members"}</button>
            </div>
        </form></section>
        {rows.length > 0 && <section className="card member-data-card member-import-errors" aria-label="Import errors"><div className="member-import-error-heading">
            <h2>Import needs correction</h2><p role="alert">No members were saved. Correct the rows below and upload again.</p>
        </div><div className="table-scroll"><table className="data-table list-table responsive-table">
            <thead><tr><th>Row</th><th>Member</th><th>Issue</th></tr></thead><tbody>{rows.map(row => <tr key={row.row}>
                <td data-label="Row">{row.row}</td><td data-label="Member">{row.member}</td><td data-label="Issue">{row.messages.join(" ")}</td>
            </tr>)}</tbody>
        </table></div></section>}
        <section className="member-import-guide"><h2>CSV columns <small lang="sw">Sehemu za CSV</small></h2>
            <div className="table-scroll"><table className="data-table list-table responsive-table">
                <thead><tr><th>Column</th><th>Required</th><th>Accepted value</th></tr></thead>
                <tbody>{config.columns.map(name => <tr key={name}><td data-label="Column"><code>{name}</code></td>
                    <td data-label="Required">{config.required_columns.includes(name) ? "Yes" : "No"}</td>
                    <td data-label="Accepted value">{csvDescriptions[name]}</td></tr>)}</tbody>
            </table></div>
            <p className="member-import-note">Usernames are generated. Passwords and church-group memberships are not imported or exported.</p>
        </section>
    </>;
}
