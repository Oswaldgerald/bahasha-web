import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {ChevronLeft, ChevronRight, KeyRound, ListFilter, MailPlus, Plus, SquarePen, UserCheck, UserX} from "lucide-react";
import {AccountEditor} from "./accountFields";
import {csrfToken, staffRequest} from "../../shared/api/staffRequest";
import {StaffShell} from "../../layouts/shell";

const root = document.getElementById("staff-root");
const {mode, pageTitle, sessionUrl, url, submitUrl} = root.dataset;
const filters = new URLSearchParams(window.location.search);
const dataUrl = url + (mode === "directory" ? window.location.search : "");
const profile = ["profile", "password"].includes(mode);
const page = {key: profile ? "web_profile" : "web_users", title: pageTitle,
    icon: mode === "password" ? "key-round" : profile ? "user-round" : "shield-check"};

function pageLink(page) {
    const params = new URLSearchParams(filters);
    params.set("page", page);
    return "?" + params;
}

function Directory({data, refresh}) {
    const [busy, setBusy] = useState(false);
    const [notice, setNotice] = useState(null);
    const actions = [
        ["setup", MailPlus, "Send setup link"],
        ["reset", KeyRound, "Send password reset link"],
        ["activate", UserCheck, "Activate account"],
        ["deactivate", UserX, "Deactivate account"],
    ];
    async function act(account, action, label) {
        if (busy || (action !== "activate" && !window.confirm(`${label} for ${account.name}?`))) return;
        setBusy(true);
        setNotice(null);
        try {
            const result = await staffRequest(account.action_url, {method: "POST",
                headers: {"Content-Type": "application/json", "X-CSRFToken": csrfToken()},
                body: JSON.stringify({action})});
            setNotice({text: result.message});
            await refresh();
        } catch (error) {
            setNotice({text: error.message, error: true});
        } finally {setBusy(false);}
    }
    return <div className="config-directory">
        <div className="list-toolbar">
            <h1 className="staff-member-title">Users &amp; Roles <small lang="sw">Watumiaji na majukumu</small></h1>
            <a className="btn-primary" href={data.create_url}><Plus aria-hidden="true" /> Add User</a>
        </div>
        <section className="member-summary" aria-label="Account summary">
            {[["total", "Total Users"], ["active", "Active"], ["administrators", "Administrators"], ["members", "Members"]]
                .map(([key, label]) => <div className="member-summary-item" key={key}><span><small>{label}</small><strong>{data.summary[key]}</strong></span></div>)}
        </section>
        <form className="config-filters" method="get" role="search" aria-label="Filter accounts">
            <div className="form-field"><label htmlFor="user-search">Search accounts</label>
                <input id="user-search" name="q" type="search" placeholder="Name, username, phone, or email" defaultValue={filters.get("q") ?? ""} /></div>
            <div className="form-field"><label htmlFor="user-role">Role</label>
                <select id="user-role" name="role" defaultValue={filters.get("role") ?? ""}>
                    <option value="">All roles</option>{data.roles.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
                </select></div>
            <div className="form-field"><label htmlFor="user-status">Status</label>
                <select id="user-status" name="account_status" defaultValue={filters.get("account_status") ?? ""}>
                    <option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option>
                </select></div>
            <div className="config-filter-actions"><button className="btn-primary"><ListFilter aria-hidden="true" /> Filter</button>
                {["q", "role", "account_status"].some(key => filters.get(key)) && <a className="btn-secondary" href={window.location.pathname}>Reset</a>}</div>
        </form>
        {notice && <div className={`flash-message ${notice.error ? "error" : "success"}`} role={notice.error ? "alert" : "status"}>{notice.text}</div>}
        <section className="card list-table-card" aria-label="User accounts">
            <div className="table-scroll"><table className={`data-table list-table responsive-table${data.items.length ? "" : " is-empty"}`}>
                <thead><tr><th scope="col">User</th><th scope="col">Phone</th><th scope="col">Church</th><th scope="col">Roles</th>
                    <th scope="col">Status</th><th scope="col" className="table-actions-heading">Actions</th></tr></thead>
                <tbody>{data.items.length ? data.items.map(account => <tr key={account.id}>
                    <td data-label="User" className="table-primary"><strong>{account.name}</strong><small>{account.username}</small>{account.email && <small>{account.email}</small>}</td>
                    <td data-label="Phone">{account.phone}</td><td data-label="Church">{account.church || "—"}</td>
                    <td data-label="Roles">{account.roles.join(", ") || "—"}</td>
                    <td data-label="Status"><span className={`status-badge ${account.active ? "is-success" : "is-neutral"}`}>{account.active ? "Active" : "Inactive"}</span>
                        {account.password_pending && <small className="account-setup-status">
                            {account.email ? "Password not set" : "Email needed for setup"}
                        </small>}
                    </td>
                    <td data-label="Actions"><div className="table-actions">
                        <a className="icon-action" href={account.edit_url} title="Edit user" aria-label={`Edit ${account.name}`}><SquarePen aria-hidden="true" /></a>
                        {actions.filter(([action]) => action === "setup" ? account.setup_available : action === "reset" ? account.reset_available
                            : !account.is_self && (action === "activate") !== account.active).map(([action, Icon, label]) =>
                            <button key={action} type="button" className="icon-action" disabled={busy} title={label}
                                aria-label={`${label}: ${account.name}`} onClick={() => act(account, action, label)}><Icon aria-hidden="true" /></button>)}
                        {account.is_self && <span className="status-badge is-neutral">You</span>}
                    </div></td>
                </tr>) : <tr><td colSpan={6} className="table-empty"><strong>No matching users</strong></td></tr>}</tbody>
            </table></div>
            {data.pages > 1 && <nav className="list-pagination" aria-label="Pagination"><span>Showing {data.start}–{data.end} of {data.count}</span>
                <div className="pagination-controls">
                    {data.page > 1 && <a className="pagination-arrow" href={pageLink(data.page - 1)} aria-label="Previous page"><ChevronLeft aria-hidden="true" /></a>}
                    <span>Page {data.page} of {data.pages}</span>
                    {data.page < data.pages && <a className="pagination-arrow" href={pageLink(data.page + 1)} aria-label="Next page"><ChevronRight aria-hidden="true" /></a>}
                </div></nav>}
        </section>
    </div>;
}

function Accounts() {
    const [state, setState] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    async function load(options) {
        const [session, data] = await Promise.all([staffRequest(sessionUrl, options), staffRequest(dataUrl, options)]);
        if (!options?.signal?.aborted) setState({session, data});
    }
    useEffect(() => {
        const controller = new AbortController();
        load({signal: controller.signal}).catch(failure => {
            if (!controller.signal.aborted) setError(failure.message);
        });
        return () => controller.abort();
    }, [attempt]);
    if (!state) return <main className="staff-bootstrap" role={error ? "alert" : "status"}>
        {error || "Loading…"} {error && <button type="button" className="btn-secondary" onClick={() => {
            setError(""); setAttempt(attempt + 1);
        }}>Retry</button>}
    </main>;
    return <StaffShell session={state.session} page={page}>
        {mode === "directory" ? <Directory data={state.data} refresh={load} />
            : <AccountEditor data={state.data} submitUrl={submitUrl} mode={mode} title={pageTitle} refresh={load} />}
    </StaffShell>;
}

createRoot(root).render(<Accounts />);
