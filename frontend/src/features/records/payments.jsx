import React from "react";
import {stamp, Table, tzs} from "../reporting/reportUI";
import {Status} from "./status";

function period({weeks, year}) {
    if (!weeks.length) return year;
    return `${weeks.length > 1 ? "Weeks" : "Week"} ${weeks.join(", ")}, ${year}`;
}

export function Payments({data}) {
    return <Table title="Mobile Money Payments" data={data} empty="No mobile money payments"
        columns={["Date", "Category", "For", "Amount", "Paid with", "Status", "Reference"]}
        rows={data.items.map(row => [row.id, [
            stamp(row.created_at), row.category, period(row), tzs(row.amount),
            <>{row.provider}<div><small>{row.phone}</small></div></>,
            <Status value={row.status} label={row.status_label} />, row.reference,
        ]])} />;
}
