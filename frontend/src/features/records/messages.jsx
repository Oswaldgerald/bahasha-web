import React from "react";
import {stamp, Table} from "../reporting/reportUI";

export function Messages({data}) {
    return <Table title="Messages" data={data} empty="No messages" columns={["Message", "Type", "Sent"]}
        rows={data.items.map(row => [row.id, [
            <><strong>{row.title}</strong><p>{row.message}</p></>, row.kind, stamp(row.sent_at),
        ]])} />;
}
