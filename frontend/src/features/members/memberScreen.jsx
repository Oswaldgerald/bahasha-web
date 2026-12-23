import React, {useEffect, useState} from "react";
import {MemberCsv} from "./memberCsv";
import {MemberEditor} from "./memberEditor";
import {MemberCard, MemberProfile} from "./memberProfile";
import {staffRequest} from "../../shared/api/staffRequest";

export function MemberScreen({config: {mode, url, submitUrl}}) {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        const options = {signal: controller.signal};
        staffRequest(url, options).then(response => {
            if (!controller.signal.aborted) setData(response);
        }).catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt, url]);

    return error ? <div className="staff-bootstrap" role="alert">{error}
        <button type="button" className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>
    </div> : !data ? <div className="staff-bootstrap" role="status">Loading&hellip;</div>
        : mode === "csv" ? <MemberCsv config={data} submitUrl={submitUrl} />
        : mode === "card" ? <MemberCard member={data} />
        : mode === "profile" ? <MemberProfile member={data} refresh={async () => setData(await staffRequest(url))} />
        : <MemberEditor config={data} url={url} submitUrl={submitUrl} edit={mode === "edit"} />;
}
