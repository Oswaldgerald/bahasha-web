import React from "react";
import {SquarePen} from "lucide-react";

export function MembershipResult({record, identifier, identifierLabel, onEdit, editUrl, editing}) {
    return <>
        <p className="reg-result-count" role="status">1 result</p>
        <ul className="reg-result-list" aria-label="Membership search results">
            <li>
                <dl>
                    <div><dt>{identifierLabel}</dt><dd>{identifier}</dd></div>
                    <div><dt>Approval</dt><dd><span className="reg-result-status">{record.approval}</span></dd></div>
                    <div><dt>Membership status</dt><dd>{record.active ? "Active" : "Inactive"}</dd></div>
                </dl>
                {editUrl ? <a className="reg-btn reg-btn-outlined" href={editUrl}>
                    <SquarePen aria-hidden="true" /> Edit information
                </a> : onEdit && <button type="button" className="reg-btn reg-btn-outlined" onClick={onEdit} disabled={editing}
                    aria-expanded={editing} aria-controls={editing ? "pending-application-editor" : undefined}>
                    <SquarePen aria-hidden="true" /> Edit information
                </button>}
            </li>
        </ul>
    </>;
}
