import React from "react";
import {
    ChurchDetails, date, Detail, EducationDetails, PersonalDetails, ResidenceDetails,
} from "../members/memberDetailCards";

function approvedOn({approved_at, approval_status}) {
    return date(approved_at) || (approval_status === "APPROVED" ? "Not recorded" : "Not yet approved");
}

export function Membership({data, profileUrl}) {
    return <div className="staff-member-profile">
        <div className="member-profile-layout">
            <Detail title="Membership" sw="Usharika" items={[
                ["Full name", data.name], ["Bahasha number", data.bahasha_number], ["Username", data.username],
                ["Status", data.is_active ? "Active" : "Inactive"], ["Approval", data.approval_label],
                ["Approved on", approvedOn(data)], ["Registered on", date(data.submitted_at)],
            ]} />
            <PersonalDetails member={data} />
        </div>
        <ChurchDetails member={data} />
        <EducationDetails member={data} edit={profileUrl} />
        <ResidenceDetails member={data} edit={profileUrl} />
    </div>;
}
