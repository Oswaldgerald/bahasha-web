import React, {useEffect, useState} from "react";
import {Contributions} from "./contributions";
import {Membership} from "./membership";
import {Messages} from "./messages";
import {Payments} from "./payments";
import {staffRequest} from "../../shared/api/staffRequest";

const screens = {
    membership: [Membership, "Usharika wangu"], contributions: [Contributions, "Sadaka zangu"],
    payments: [Payments, "Malipo yangu"], messages: [Messages, "Taarifa zangu"],
};

export function Records({config: {mode, pageTitle, url}, search, session}) {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    const [Screen, sw] = screens[mode];

    useEffect(() => {
        const controller = new AbortController();
        const {signal} = controller;
        staffRequest(url + search, {signal})
            .then(result => {if (!signal.aborted) setData(result);})
            .catch(failure => {if (!signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt, url, search]);

    function retry() {
        setError("");
        setAttempt(attempt + 1);
    }

    if (error) return <div className="staff-bootstrap" role="alert">{error}
        <button type="button" className="btn-secondary" onClick={retry}>Retry</button>
    </div>;
    if (!data) return <div className="staff-bootstrap" role="status">Loading…</div>;
    return <div className="report-page">
        <h1 className="staff-member-title">{pageTitle} <small lang="sw">{sw}</small></h1>
        <Screen data={data} profileUrl={session.urls.profile} />
    </div>;
}
