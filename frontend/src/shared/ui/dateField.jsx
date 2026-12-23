import React, {useEffect, useRef, useState} from "react";
import {CalendarDays, X} from "lucide-react";
import {DayPicker} from "react-day-picker";

const tanzania = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Dar_es_Salaam", year: "numeric", month: "2-digit", day: "2-digit",
});

const LAST_DATE = "9999-12-31";

function calendarDate(iso) {
    if (!iso) return undefined;
    const [year, month, day] = iso.split("-").map(Number);
    const date = new Date(2000, 0, 1, 12);
    date.setFullYear(year, month - 1, day);
    return date;
}

function isoDate(date) {
    const pad = value => String(value).padStart(2, "0");
    return [String(date.getFullYear()).padStart(4, "0"), pad(date.getMonth() + 1), pad(date.getDate())].join("-");
}

function displayDate(iso) {
    return iso ? iso.split("-").reverse().join("/") : "";
}

function parseDate(text) {
    const value = text.trim();
    const match = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(value);
    const iso = match ? [match[3], match[2].padStart(2, "0"), match[1].padStart(2, "0")].join("-") : value;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso) || iso.startsWith("0000")) return "";
    return isoDate(calendarDate(iso)) === iso ? iso : "";
}

function dateProblem(text, iso, latest) {
    if (!text.trim()) return "";
    if (!iso) return "Enter a valid date (DD/MM/YYYY).";
    return iso > latest ? "The date cannot be in the future." : "";
}

function calendarRange(today, selected, pastOnly) {
    const year = today.getFullYear();
    const chosenYear = selected?.getFullYear() ?? year;
    const startMonth = new Date(Math.min(year - 120, chosenYear), 0);
    if (!pastOnly) return {startMonth, endMonth: new Date(Math.max(year + 25, chosenYear), 11), defaultMonth: selected ?? today};
    const defaultMonth = selected && selected < today ? selected : today;
    return {startMonth, endMonth: today, defaultMonth, disabled: {after: today}};
}

export function DateField({label, name, value, defaultValue, onChange, disabled, pastOnly = false, ...props}) {
    const [text, setText] = useState(() => displayDate(value ?? defaultValue));
    const [open, setOpen] = useState(false);
    const input = useRef(null);
    const dialog = useRef(null);
    const trigger = useRef(null);
    const selected = parseDate(text);
    const todayIso = tanzania.format(new Date());
    const latest = pastOnly ? todayIso : LAST_DATE;

    useEffect(() => {
        if (value !== undefined) {
            setText(current => parseDate(current) === (value ?? "") ? current : displayDate(value));
        }
    }, [value]);

    function update(next) {
        const iso = parseDate(next);
        setText(next);
        input.current.setCustomValidity(dateProblem(next, iso, latest));
        onChange?.(iso);
    }

    function choose(date) {
        update(date ? displayDate(isoDate(date)) : "");
        dialog.current.close();
    }

    const today = calendarDate(todayIso);
    const selectedDate = calendarDate(selected);

    return <div className="date-field">
        <input {...props} ref={input} type="text" placeholder="DD/MM/YYYY" autoComplete="off"
            disabled={disabled} value={text} maxLength={10} onChange={event => update(event.target.value)}
            onBlur={() => {if (selected) setText(displayDate(selected));}} />
        <input type="hidden" name={name} value={selected} disabled={disabled} />
        <button type="button" ref={trigger} className="date-field-picker" disabled={disabled}
            aria-haspopup="dialog" aria-expanded={open}
            title="Open calendar / Fungua kalenda" aria-label={`Open calendar: ${label}`}
            onClick={() => {dialog.current.showModal(); setOpen(true);}}><CalendarDays aria-hidden="true" /></button>
        <dialog ref={dialog} className="date-calendar" aria-label={label}
            onClose={() => {setOpen(false); trigger.current?.focus();}}
            onClick={event => {if (event.target === event.currentTarget) dialog.current.close();}}>
            {open && <div className="date-calendar-content">
                <header className="date-calendar-header">
                    <strong>{label}</strong>
                    <button type="button" className="date-calendar-dismiss" aria-label="Close calendar"
                        onClick={() => dialog.current.close()}><X aria-hidden="true" /></button>
                </header>
                <DayPicker mode="single" selected={selectedDate} onSelect={choose} today={today}
                    {...calendarRange(today, selectedDate, pastOnly)} captionLayout="dropdown" navLayout="after"
                    reverseYears fixedWeeks weekStartsOn={1} autoFocus />
                <footer className="date-calendar-actions">
                    <button type="button" onClick={() => choose(undefined)}>Clear <span lang="sw">Futa</span></button>
                    <button type="button" onClick={() => choose(today)}>Today <span lang="sw">Leo</span></button>
                </footer>
            </div>}
        </dialog>
    </div>;
}
