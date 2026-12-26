import React, {useState} from "react";
import {ArrowLeft, Check, Plus, Printer, SquarePen, X} from "lucide-react";
import {ChurchDetails, date, Detail, EducationDetails, PersonalDetails, ResidenceDetails} from "./memberDetailCards";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";

const money = new Intl.NumberFormat("en-TZ", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const tzs = value => "TZS " + money.format(value);

function History({title, labels, rows, empty, action}) {
    const actions = rows.some(row => row.edit || row.note);
    return <section className="card member-data-card">
        <div className="member-section-heading"><h2>{title}</h2>{action}</div>
        <div className="member-table-wrap" role="region" aria-label={title} tabIndex={0}>
            <table className="data-table member-history-table">
                <thead><tr>{[...labels, ...(actions ? ["Actions"] : [])].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
                <tbody>{rows.length ? rows.map(row => <tr key={row.id}>
                    {row.values.map((value, index) => <td key={labels[index]}>{value}</td>)}
                    {actions && <td>{row.edit ? <a className="icon-action" href={row.edit} title={row.label}
                        aria-label={row.label}><SquarePen aria-hidden="true" /></a> : row.note}</td>}
                </tr>) : <tr><td colSpan={labels.length} className="member-empty-state">{empty}</td></tr>}</tbody>
            </table>
        </div>
    </section>;
}

export function MemberProfile({member, refresh}) {
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState(null);
    const edit = section => member.edit_url && member.edit_url + "#" + section;
    async function review(decision) {
        if (busy || (decision === "reject" && !window.confirm(`Reject ${member.name}'s registration?`))) return;
        setBusy(true);
        setMessage(null);
        try {
            const result = await staffRequest(member.review_url, {
                method: "POST", headers: {"X-CSRFToken": csrfToken(), "Content-Type": "application/json"},
                body: JSON.stringify({decision}),
            });
            setMessage({text: `Member ${result.approval_status.toLowerCase()}.`});
            await refresh();
        } catch (error) {
            setMessage({text: error.message, error: true});
        } finally {setBusy(false);}
    }
    return <div className="staff-member-profile">
        <header className="member-profile-header">
            <div className="member-profile-identity"><span className="member-profile-initial" aria-hidden="true">
                {member.picture_url ? <img src={member.picture_url} alt="" /> : member.name.slice(0, 1).toUpperCase()}
            </span><div><div className="member-profile-name-row"><h1>{member.name}</h1>
                <span className={`member-badge approval-${member.approval_status.toLowerCase()}`}>{member.approval_label}</span>
            </div><p>{member.bahasha_number} · {member.church}</p></div></div>
            <div className="member-profile-actions">
                <a className="btn-secondary" href={member.links.directory}><ArrowLeft aria-hidden="true" /> Washarika</a>
                <a className="btn-secondary" href={member.links.card}><Printer aria-hidden="true" /> Bahasha Card</a>
                {member.edit_url && <a className="btn-primary" href={member.edit_url}><SquarePen aria-hidden="true" /> Edit Member</a>}
            </div>
        </header>
        {message && <div className={`flash-message ${message.error ? "error" : "success"}`} role={message.error ? "alert" : "status"}>{message.text}</div>}
        <section className="member-profile-stats" aria-label="Member contribution summary">
            <div><span>Total Contributed</span><strong>{tzs(member.contributed)}</strong><small>{member.contribution_count} posted transactions{Number(member.opening_total) > 0 && ` + ${tzs(member.opening_total)} opening`}</small></div>
            <div><span>Annual Targets</span><strong>{tzs(member.target_total)}</strong><small>{member.targets.length} pledges</small></div>
            <div><span>Remaining Target</span><strong>{tzs(member.target_remaining)}</strong></div>
        </section>
        <div className="member-profile-layout">
            <PersonalDetails member={member} edit={edit("personal-details")} />
            <Detail title="Account Status" sw="Hali ya akaunti" edit={edit("login-account")} items={[
                ["Username", member.username], ["Account", member.is_active ? "Active" : "Inactive"], ["Approval", member.approval_label],
                ["Approved on", date(member.approved_at) || "Not yet approved"], ["Member since", date(member.submitted_at)],
                ...(member.last_rejected_at ? [["Last rejected on", date(member.last_rejected_at)]] : []),
            ]}>{member.review_url && <div className="member-profile-actions">
                <button className="member-action member-action-approve" type="button" disabled={busy} onClick={() => review("approve")}><Check aria-hidden="true" /> Approve</button>
                <button className="member-action member-action-reject" type="button" disabled={busy} onClick={() => review("reject")}><X aria-hidden="true" /> Reject</button>
            </div>}</Detail>
        </div>
        <ChurchDetails member={member} edit={edit("church-membership")} />
        <EducationDetails member={member} edit={edit("education-work")} />
        <ResidenceDetails member={member} edit={edit("residence")} />
        <History title="Annual Targets" empty="No annual targets" labels={["Category", "Target", "Contributed", "Remaining", "Completion"]}
            action={member.links.add_pledge && <a className="btn-secondary" href={member.links.add_pledge}><Plus aria-hidden="true" /> Add pledge</a>}
            rows={member.targets.map(row => ({id: row.id, edit: row.edit_url, label: `Edit ${row.category} pledge`,
                values: [<><strong>{row.category}</strong><small>{row.year}</small></>, tzs(row.target),
                    tzs(row.contributed), tzs(row.remaining), money.format(row.completion) + "%"]}))} />
        <History title="Recent Contributions" empty="No posted contributions" labels={["Date", "Week", "Category", "Amount"]}
            rows={member.contributions.map(row => ({id: row.id, edit: row.edit_url, label: `Edit ${row.category} contribution`,
                note: row.source === "ONLINE_PAYMENT" ? "Online payment" : null,
                values: [date(row.date), `Week ${row.week}`, row.category, tzs(row.amount)]}))} />
    </div>;
}

export function MemberCard({member}) {
    return <>
        <div className="list-toolbar no-print">
            <a className="btn-secondary" href={member.detail_url}><ArrowLeft aria-hidden="true" /> Member profile</a>
            <button className="btn-primary" type="button" onClick={() => window.print()}><Printer aria-hidden="true" /> Print Card</button>
        </div>
        <article className="bahasha-card">
            <div className="card-header"><h2>{member.church}</h2><p>Bahasha Contribution Card</p></div>
            <div className="card-body"><div className="bahasha-number">{member.bahasha_number}</div><h3>{member.name}</h3>
                <p><strong>Jumuiya:</strong> {member.jumuiya || "—"}</p>
                <p><strong>Phone:</strong> {member.phone}</p><p><strong>Roles:</strong> {member.roles.join(", ")}</p>
            </div><div className="card-footer">Use this Bahasha number when making contributions.</div>
        </article>
    </>;
}
