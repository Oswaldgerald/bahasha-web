import React from "react";

const tones = {
    posted: "is-success", succeeded: "is-success", reversed: "is-danger", failed: "is-danger",
    pending: "is-info", processing: "is-info", pending_customer_action: "is-info",
};

export function Status({value, label}) {
    return <span className={`status-badge ${tones[value.toLowerCase()] ?? "is-neutral"}`}>{label}</span>;
}
