import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {Activity, Compose} from "./activity";
import {staffRequest} from "../../shared/api/staffRequest";
import {Report} from "./reports";
import {StaffShell} from "../../layouts/shell";

const root = document.getElementById("staff-root");
const {mode, pageTitle, sessionUrl, url, submitUrl} = root.dataset;
const pages = {
    summary: ["web_contribution_summary_report", "chart-no-axes-combined"], statement: ["web_member_statement_report", "receipt-text"],
    weekly: ["web_weekly_collection_report", "calendar-range"], notifications: ["web_notifications", "bell"],
    compose: ["web_notifications", "bell"], audit: ["web_audit_logs", "scroll-text"],
};
const [key, icon] = pages[mode];

function Reporting() {
    const [state, setState] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        const options = {signal: controller.signal};
        Promise.all([staffRequest(sessionUrl, options), staffRequest(url + (submitUrl ? "" : window.location.search), options)])
            .then(([session, data]) => {if (!controller.signal.aborted) setState({session, data});})
            .catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt]);
    if (!state) return <main className="staff-bootstrap" role={error ? "alert" : "status"}>{error || "Loading…"}
        {error && <>
            <button className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>
            {window.location.search && <a className="btn-secondary" href={window.location.pathname}>Reset filters</a>}
        </>}
    </main>;
    return <StaffShell session={state.session} page={{key, icon, title: pageTitle}}>
        {mode === "compose" ? <Compose data={state.data} submitUrl={submitUrl} />
            : ["notifications", "audit"].includes(mode) ? <Activity data={state.data} audit={mode === "audit"} />
            : <Report data={state.data} mode={mode} title={pageTitle} session={state.session} />}
    </StaffShell>;
}

createRoot(root).render(<Reporting />);
