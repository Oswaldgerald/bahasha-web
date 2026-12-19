import React, {useEffect, useState} from "react";
import {createRoot} from "react-dom/client";
import {MemberCsv} from "./memberCsv";
import {MemberEditor} from "./memberEditor";
import {MemberCard, MemberProfile} from "./memberProfile";
import {staffRequest} from "../../shared/api/staffRequest";
import {StaffShell} from "../../layouts/shell";

const root = document.getElementById("staff-root");
const {mode, pageTitle, sessionUrl, url, submitUrl} = root.dataset;
const page = {key: "web_members", title: pageTitle, icon: "contact-round"};

function Screen() {
    const [session, setSession] = useState(null);
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        const options = {signal: controller.signal};
        Promise.all([staffRequest(sessionUrl, options), staffRequest(url, options)]).then(([identity, response]) => {
            if (!controller.signal.aborted) {setSession(identity); setData(response);}
        }).catch(failure => {if (!controller.signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt]);

    const body = error ? <div className="staff-bootstrap" role="alert">{error}
        <button type="button" className="btn-secondary" onClick={() => {setError(""); setAttempt(attempt + 1);}}>Retry</button>
    </div> : !data ? <div className="staff-bootstrap" role="status">Loading&hellip;</div>
        : mode === "csv" ? <MemberCsv config={data} submitUrl={submitUrl} />
        : mode === "card" ? <MemberCard member={data} />
        : mode === "profile" ? <MemberProfile member={data} refresh={async () => setData(await staffRequest(url))} />
        : <MemberEditor config={data} url={url} submitUrl={submitUrl} edit={mode === "edit"} />;
    return session ? <StaffShell session={session} page={page}>{body}</StaffShell> : <main>{body}</main>;
}

createRoot(root).render(<Screen />);
