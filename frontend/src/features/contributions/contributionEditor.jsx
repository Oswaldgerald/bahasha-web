import React, {useEffect, useRef, useState} from "react";
import {FileCheck, FileSpreadsheet, FolderOpen, HandCoins, LockKeyhole, Save, ScanLine, X} from "lucide-react";
import {BusyIcon} from "../../shared/ui/crossLoader";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";
import {DateField} from "../../shared/ui/dateField";

const labels = {
    q: ["Search", "Tafuta"], church: ["Church", "Kanisa"], member: ["Member", "Msharika"],
    financial_year: ["Financial Year", "Mwaka wa fedha"], contribution_week: ["Contribution Week", "Wiki ya sadaka"],
    category: ["Category", "Aina ya sadaka"], selected_category: ["Category", "Aina ya sadaka"],
    amount: ["Amount (TZS)", "Kiasi"], contribution_date: ["Contribution Date", "Tarehe ya sadaka"],
    status: ["Status", "Hali"], remarks: ["Remarks", "Maelezo"],
};

const pickLabels = {
    church: "Select church", member: "Select member", financial_year: "Select financial year",
    contribution_week: "Select contribution week", category: "Select category",
};

function SearchSelect({field, initial, onChange, emptyLabel, ...props}) {
    const ref = useRef(null);
    useEffect(() => {
        if (!window.Choices) return;
        const select = new window.Choices(ref.current, {allowHTML: false, shouldSort: false,
            itemSelectText: "", searchPlaceholderValue: "Search / Tafuta", labelId: props.id + "-label"});
        return () => select.destroy();
    }, [props.id]);
    return <select ref={ref} defaultValue={initial} {...props} onChange={event => onChange(event.target.value)}>
        {field.choices.map(([key, label]) => <option value={key} key={key}>{key === "" && emptyLabel ? emptyLabel : label}</option>)}
    </select>;
}

function Errors({items, id}) {
    return items?.length ? <ul className="errorlist" id={id}>{items.map((item, i) => <li key={i}>{item}</li>)}</ul> : null;
}

export function ContributionField({name, field, value, onChange, errors, entry = false}) {
    const [label, sw] = labels[name];
    const id = "contribution-" + name;
    const props = {id, name, required: field.required, "aria-invalid": Boolean(errors?.length),
        "aria-describedby": errors?.length ? id + "-errors" : undefined};
    return <div className={`form-field${name === "remarks" ? " form-field-wide" : ""}`}>
        <label id={id + "-label"} htmlFor={id}>{label} <small className="field-translation" lang="sw">{sw}</small></label>
        {field.disabled ? <div className={entry ? "contribution-readonly" : undefined}>
            <input id={id} readOnly value={field.choices.find(([key]) => key === value)?.[1] ?? "Not assigned"} />
            {entry && <LockKeyhole aria-hidden="true" />}
        </div>
            : field.kind === "select" ? <SearchSelect {...props} field={field} initial={value} onChange={onChange}
                emptyLabel={entry ? pickLabels[name] : undefined} />
            : field.kind === "textarea" ? <textarea {...props} rows={3} value={value} onChange={event => onChange(event.target.value)} />
            : field.kind === "date" ? <DateField {...props} label={label} value={value ?? ""} onChange={onChange} />
            : <input {...props} type={field.kind} value={value} step={name === "amount" ? "0.01" : undefined}
                min={name === "amount" ? "0.01" : undefined} placeholder={name === "q" ? "Name, Bahasha number, or reference" : undefined}
                maxLength={name === "q" ? 120 : field.max_length ?? undefined} onChange={event => onChange(event.target.value)} />}
        <Errors items={errors} id={id + "-errors"} />
    </div>;
}

function WorkbookPicker({file, onFile, errors, busy}) {
    const input = useRef(null);
    const [dragging, setDragging] = useState(false);
    const [fileError, setFileError] = useState("");
    function choose(value) {
        setFileError("");
        onFile(null);
        if (!value) return;
        if (!value.name.toLowerCase().endsWith(".xlsx") || value.size > 5 * 1024 * 1024) {
            setFileError("Choose an Excel (.xlsx) file of 5 MB or less.");
            input.current.value = "";
        } else onFile(value);
    }
    return <div className={`upload-file-field${dragging ? " is-dragging" : ""}`}>
        <label htmlFor="contribution-workbook" className="contribution-file-dropzone"
            onDragOver={event => {event.preventDefault(); if (!busy) setDragging(true);}}
            onDragLeave={() => setDragging(false)}
            onDrop={event => {event.preventDefault(); setDragging(false); if (!busy) choose(event.dataTransfer.files[0]);}}>
            <input id="contribution-workbook" ref={input} type="file" accept=".xlsx" disabled={busy}
                onChange={event => choose(event.target.files[0])} />
            <span className="contribution-file-dropzone-icon"><FileSpreadsheet aria-hidden="true" /></span>
            <span className="contribution-file-dropzone-copy"><strong>Drop your Excel file here</strong><small lang="sw">Buruta faili hapa au chagua faili</small></span>
            <span className="contribution-file-browse"><FolderOpen aria-hidden="true" /> Choose Excel file</span>
            <span className="contribution-file-limits">XLSX · Up to 5 MB and 5,000 rows</span>
        </label>
        {file && <div className="contribution-file-selection" role="status">
            <span className="contribution-file-selection-icon"><FileCheck aria-hidden="true" /></span>
            <span className="contribution-file-selection-copy"><strong>{file.name}</strong><small>{Math.max(1, Math.ceil(file.size / 1024))} KB</small></span>
            <button type="button" className="contribution-file-remove" title="Remove file" aria-label="Remove file"
                disabled={busy} onClick={() => {input.current.value = ""; choose(null);}}><X aria-hidden="true" /></button>
        </div>}
        <div role="alert"><Errors items={fileError ? [fileError] : errors} /></div>
    </div>;
}

const dependents = ["member", "financial_year", "contribution_week", "category", "selected_category"];
const memberFields = ["church", "member", "financial_year", "contribution_week"];
export function ContributionEditor({data, url, submit, mode}) {
    const upload = mode === "upload";
    const [config, setConfig] = useState(data);
    const [values, setValues] = useState(() => Object.fromEntries(Object.entries(data.fields).map(([name, spec]) => [name, spec.value])));
    const [revision, setRevision] = useState(0);
    const [loading, setLoading] = useState(false);
    const [optionsError, setOptionsError] = useState("");
    const [errors, setErrors] = useState({});
    const [file, setFile] = useState(null);
    const [busy, setBusy] = useState(false);
    const summary = useRef(null);

    async function loadOptions(church, year) {
        setLoading(true); setOptionsError("");
        try {
            const next = await staffRequest(url + "?" + new URLSearchParams({church, year}));
            setConfig(next);
            setRevision(value => value + 1);
        } catch (failure) {setOptionsError(failure.message);}
        finally {setLoading(false);}
    }

    function update(name, value) {
        const next = {...values, [name]: value};
        if (name === "church") {
            for (const field of dependents) if (field in next) next[field] = "";
        } else if (name === "financial_year") next.contribution_week = "";
        setValues(next);
        if (["church", "financial_year"].includes(name)) loadOptions(next.church, next.financial_year);
    }

    async function save(event) {
        event.preventDefault();
        if (busy || loading || optionsError || upload && !file) return;
        setBusy(true); setErrors({});
        const fields = Object.fromEntries(Object.entries(values).filter(([name]) => !config.fields[name].disabled && name !== "file"));
        const headers = {"X-CSRFToken": csrfToken()};
        let body;
        if (upload) {
            body = new FormData();
            Object.entries(fields).forEach(([name, value]) => body.append(name, value));
            body.append("file", file);
        } else {
            headers["Content-Type"] = "application/json";
            body = JSON.stringify({fields});
        }
        try {
            const result = await staffRequest(submit, {method: "POST", headers, body});
            window.location.assign(result.redirect);
        } catch (failure) {
            setErrors(failure.result?.errors ?? {__all__: [failure.message]});
            requestAnimationFrame(() => summary.current?.focus());
        } finally {setBusy(false);}
    }

    function renderField([name, spec]) {
        return <ContributionField key={dependents.includes(name) ? name + revision : name} name={name}
            field={spec} value={values[name]} onChange={value => update(name, value)} errors={errors[name]} entry={!upload} />;
    }

    const fields = Object.entries(config.fields).filter(([name]) => name !== "file");
    const EntryIcon = upload ? FileSpreadsheet : HandCoins;

    return <>
        <section className="card standard-form-card contribution-entry-card" aria-labelledby="contribution-entry-title">
            <header className="form-section-header contribution-entry-heading">
                <span className="form-section-icon"><EntryIcon aria-hidden="true" /></span>
                <div>
                <h1 id="contribution-entry-title">{upload ? "Upload Contribution File" : mode === "edit" ? "Edit Contribution" : "Record Contribution"}</h1>
                <p lang="sw">{upload ? "Pakia faili la sadaka" : "Sadaka ya msharika"}</p>
                </div>
            </header>
            <form className="standard-form" onSubmit={save}>
                {Object.keys(errors).length > 0 && <div role="alert" tabIndex={-1} ref={summary}>
                    {errors.__all__ ? <Errors items={errors.__all__} /> : "Review the fields marked below."}
                </div>}
                {optionsError && <div role="alert">{optionsError} <button type="button" className="btn-secondary"
                    onClick={() => loadOptions(values.church, values.financial_year)}>Retry</button></div>}
                {upload ? <fieldset className="member-editor-fields" disabled={busy || loading}>
                    <div className="form-grid">{fields.map(renderField)}
                        <WorkbookPicker file={file} onFile={setFile} busy={busy} errors={errors.file} />
                    </div>
                </fieldset> : <>
                    <fieldset className="member-editor-fields contribution-entry-group" disabled={busy || loading}>
                        <legend>Member and period <small lang="sw">Msharika na kipindi</small></legend>
                        <div className="form-grid">{fields.filter(([name]) => memberFields.includes(name)).map(renderField)}</div>
                    </fieldset>
                    <fieldset className="member-editor-fields contribution-entry-group" disabled={busy || loading}>
                        <legend>Payment details <small lang="sw">Taarifa za sadaka</small></legend>
                        <div className="form-grid">{fields.filter(([name]) => !memberFields.includes(name)).map(renderField)}</div>
                    </fieldset>
                </>}
                <div className="form-actions contribution-upload-actions contribution-entry-actions">
                    <a className="btn-secondary" href={config.cancel_url}>Cancel · Ghairi</a>
                    <button className="btn-primary" type="submit" disabled={busy || loading || Boolean(optionsError) || upload && !file}>
                        <BusyIcon busy={busy} icon={upload ? ScanLine : Save} />
                        {busy ? "Saving…" : upload ? "Validate contributions" : "Save contribution"}
                    </button>
                </div>
            </form>
        </section>
        {upload && <section className="upload-format-guide"><h2>Required Excel format <small lang="sw">Muundo wa faili</small></h2>
            <div className="table-scroll"><table className="data-table data-table-compact"><thead>
                <tr><th scope="col">Bahasha Number</th><th scope="col">Amount</th></tr></thead>
                <tbody><tr><td>B001</td><td>5000</td></tr><tr><td>B002</td><td>10000</td></tr></tbody>
            </table></div></section>}
    </>;
}
