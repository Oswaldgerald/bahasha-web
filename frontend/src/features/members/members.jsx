import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {Check, ChevronLeft, ChevronRight, Clock, Download, Eye, FileUp, ListFilter, Plus,
    Search, SquarePen, UserCheck, UsersRound, UserX, X} from "lucide-react";
import {StaffShell} from "../../layouts/shell";
import {ApplicationCode} from "./applicationCode";

const root = document.getElementById("staff-root");
const queue = root.dataset.mode === "approvals";
const page = queue
    ? {key: "web_member_approvals", title: "Member Approvals", icon: "user-check"}
    : {key: "web_members", title: "Members / Washarika", icon: "contact-round"};
const dateFormat = new Intl.DateTimeFormat("en-TZ", {
    dateStyle: "medium", timeStyle: "short", timeZone: "Africa/Dar_es_Salaam",
});

async function api(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401) window.location.assign(root.dataset.loginUrl);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "The request could not be completed.");
    }
    return data;
}

function ActionLink({href, icon: Icon, title, caption, primary}) {
    return <a href={href} className={primary ? "btn-primary" : "btn-secondary"}>
        <Icon aria-hidden="true" /><span className="member-button-copy">
            <strong>{title}</strong><small lang="sw">{caption}</small>
        </span>
    </a>;
}

function DirectoryControls({data}) {
    const filters = new URLSearchParams(window.location.search);
    return <>
        <div className="list-toolbar">
            <h1 className="staff-member-title">Members <small lang="sw">Washarika</small></h1>
            <div className="list-toolbar-actions">
                {data.links.export && <ActionLink href={data.links.export} icon={Download} title="Export Members" caption="Pakua washarika" />}
                {data.links.upload && <ActionLink href={data.links.upload} icon={FileUp} title="Upload Members" caption="Pakia washarika" />}
                <ActionLink href={data.links.create} icon={Plus} title="Add Member" caption="Ongeza msharika" primary />
            </div>
        </div>
        <section className="member-summary" aria-label="Member summary">
            {[
                ["total", "Total Members", UsersRound], ["approved", "Approved", UserCheck],
                ["pending", "Pending Review", Clock], ["inactive", "Inactive", UserX],
            ].map(([key, label, Icon]) => {
                const Tag = key === "pending" ? "a" : "div";
                return <Tag key={key} className={`member-summary-item${key === "pending" ? " member-approvals-link" : ""}`}
                    href={key === "pending" ? data.links.approvals : undefined}>
                    <span className={`member-summary-icon summary-${key}`}><Icon aria-hidden="true" /></span>
                    <span><small>{label}</small><strong>{data.summary[key]}</strong></span>
                </Tag>;
            })}
        </section>
        <form method="get" className="member-filters" role="search">
            <div className="member-search-field">
                <Search aria-hidden="true" />
                <label className="sr-only" htmlFor="member-search">Search members</label>
                <input id="member-search" type="search" name="q" defaultValue={filters.get("q") ?? ""}
                    placeholder="Name, phone, username, or Bahasha number" />
            </div>
            <div><label className="sr-only" htmlFor="approval-filter">Approval status</label>
                <select id="approval-filter" name="approval_status" defaultValue={filters.get("approval_status") ?? ""}>
                    <option value="">All approval states</option><option value="PENDING">Pending</option>
                    <option value="APPROVED">Approved</option><option value="REJECTED">Rejected</option>
                </select>
            </div>
            <div><label className="sr-only" htmlFor="activity-filter">Account status</label>
                <select id="activity-filter" name="activity_status" defaultValue={filters.get("activity_status") ?? ""}>
                    <option value="">All account states</option><option value="active">Active</option>
                    <option value="inactive">Inactive</option>
                </select>
            </div>
            <button className="btn-primary member-filter-button"><ListFilter aria-hidden="true" /> Filter</button>
            {["q", "approval_status", "activity_status"].some(key => filters.get(key)) &&
                <a className="member-clear-filter" href={data.links.directory}>Clear</a>}
        </form>
    </>;
}

function Pager({data}) {
    if (data.pages <= 1) return null;
    function href(number) {
        const params = new URLSearchParams(window.location.search);
        params.set("page", number);
        return `?${params}`;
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

function MemberTable({data, busy, onReview}) {
    const columns = queue ? ["Member", "Phone", "Church", "Submitted", "Actions"]
        : ["Member", "Bahasha No.", "Church / Jumuiya", "Approval", "Account", "Actions"];
    return <section className="card list-table-card" aria-label={queue ? "Pending member approvals" : "Member records"}>
        <div className="table-scroll">
            <table className={`data-table list-table responsive-table${queue ? "" : " is-wide"}${data.items.length ? "" : " is-empty"}`}>
                <thead><tr>{columns.map(label => <th key={label} scope="col" className={label === "Actions" ? "table-actions-heading" : undefined}>{label}</th>)}</tr></thead>
                <tbody>{data.items.length ? data.items.map(member => <tr key={member.id}>
                    <td data-label="Member">
                        <a href={member.detail_url} className="member-identity">
                            <span className="member-initial" aria-hidden="true">{member.name.slice(0, 1).toUpperCase()}</span>
                            <span><strong>{member.name}</strong><small>{queue ? member.username : member.phone}</small></span>
                        </a>
                    </td>
                    {queue ? <>
                        <td data-label="Phone">{member.phone || "—"}</td>
                        <td data-label="Church">{member.church}</td>
                        <td data-label="Submitted"><time dateTime={member.submitted_at}>{dateFormat.format(new Date(member.submitted_at))}</time></td>
                    </> : <>
                        <td data-label="Bahasha No."><span className="bahasha-number">{member.bahasha_number}</span></td>
                        <td data-label="Church / Jumuiya"><span className="member-placement">
                            <strong>{member.church}</strong><small>{member.jumuiya || "No Jumuiya assigned"}</small>
                        </span></td>
                        <td data-label="Approval"><span className={`member-badge approval-${member.approval_status.toLowerCase()}`}>{member.approval_label}</span></td>
                        <td data-label="Account"><span className={`member-account-state ${member.is_active ? "is-active" : "is-inactive"}`}>
                            <span aria-hidden="true" />{member.is_active ? "Active" : "Inactive"}
                        </span></td>
                    </>}
                    <td data-label="Actions"><div className="table-actions">
                        <a className="icon-action" href={member.detail_url} title="View member" aria-label={`View ${member.name}`}><Eye aria-hidden="true" /></a>
                        {!queue && member.edit_url && <a className="icon-action" href={member.edit_url} title="Edit member" aria-label={`Edit ${member.name}`}><SquarePen aria-hidden="true" /></a>}
                        {member.review_url && <>
                            {queue && member.application_code_url && <ApplicationCode member={member} disabled={busy} />}
                            <button type="button" className="member-action member-action-approve" disabled={busy} onClick={() => onReview(member, "approve")}><Check aria-hidden="true" /> Approve</button>
                            <button type="button" className="member-action member-action-reject" disabled={busy} onClick={() => onReview(member, "reject")}><X aria-hidden="true" /> Reject</button>
                        </>}
                    </div></td>
                </tr>) : <tr><td colSpan={columns.length} className="table-empty">
                    <strong>{queue ? "No pending approvals" : "No members found"}</strong>
                    <span lang="sw">{queue ? "Hakuna maombi yanayosubiri idhini" : "Hakuna washarika waliopatikana"}</span>
                </td></tr>}</tbody>
            </table>
        </div>
        <Pager data={data} />
    </section>;
}

function Members() {
    const [session, setSession] = useState(null);
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");
    const [busy, setBusy] = useState(false);
    const [attempt, setAttempt] = useState(0);
    const dataUrl = root.dataset.directoryUrl + window.location.search;

    useEffect(() => {
        const controller = new AbortController();
        const options = {signal: controller.signal};
        Promise.all([api(root.dataset.sessionUrl, options), api(dataUrl, options)])
            .then(([identity, records]) => {
                if (!controller.signal.aborted) {
                    setSession(identity);
                    setData(records);
                }
            }).catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt, dataUrl]);

    async function review(member, decision) {
        if (busy || (decision === "reject" && !window.confirm(`Reject ${member.name}'s registration?`))) return;
        setBusy(true);
        setError("");
        setNotice("");
        try {
            const result = await api(member.review_url, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": document.querySelector("#staff-csrf input").value,
                },
                body: JSON.stringify({decision}),
            });
            setNotice(`${member.name}: ${result.approval_status.toLowerCase()}.`);
            try {
                setData(await api(dataUrl));
            } catch {
                setError("Decision saved. Reload the list to see the latest records.");
                setData(null);
            }
        } catch (failure) {
            setError(failure.message);
        } finally {
            setBusy(false);
        }
    }

    const body = <>
        {notice && <div className="flash-message success" role="status">{notice}</div>}
        {error && <div className="staff-bootstrap" role="alert">
            <span>{error}</span><button type="button" className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Reload list</button>
        </div>}
        {data ? <>
            {queue ? <div className="list-toolbar">
                <div><h1 className="staff-member-title">Member Approvals <small lang="sw">Idhini za washarika</small></h1>
                    <p>{data.count} awaiting review</p></div>
                <ActionLink href={data.links.directory} icon={UsersRound} title="All Members" caption="Washarika wote" />
            </div> : <DirectoryControls data={data} />}
            <MemberTable data={data} busy={busy} onReview={review} />
        </> : !error && <div className="staff-bootstrap" role="status">Loading washarika&hellip;</div>}
    </>;
    return session ? <StaffShell session={session} page={page}>{body}</StaffShell> : <main>{body}</main>;
}

createRoot(root).render(<Members />);
