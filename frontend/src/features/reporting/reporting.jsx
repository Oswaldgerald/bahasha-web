import React, {useEffect, useState} from "react";
import {Activity, Compose} from "./activity";
import {staffRequest} from "../../shared/api/staffRequest";
import {Report} from "./reports";

export function Reporting({config: {mode, pageTitle, url, submitUrl}, search, session}) {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        const options = {signal: controller.signal};
        staffRequest(url + (submitUrl ? "" : search), options)
            .then(result => {if (!controller.signal.aborted) setData(result);})
            .catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt, url, submitUrl, search]);
    if (!data) return <div className="staff-bootstrap" role={error ? "alert" : "status"}>{error || "Loading…"}
        {error && <>
            <button className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>
            {search && <a className="btn-secondary" href={window.location.pathname}>Reset filters</a>}
        </>}
    </div>;
    return mode === "compose" ? <Compose data={data} submitUrl={submitUrl} />
        : ["notifications", "audit"].includes(mode) ? <Activity data={data} audit={mode === "audit"} search={search} />
        : <Report {...{data, mode, session, search}} title={pageTitle} />;
}
