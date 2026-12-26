import React from "react";
import {SquarePen} from "lucide-react";

const dates = new Intl.DateTimeFormat("en-TZ", {dateStyle: "medium", timeZone: "Africa/Dar_es_Salaam"});
export const date = value => value ? dates.format(new Date(value)) : null;
const answer = value => value == null ? "Not recorded" : value ? "Yes" : "No";
const dateRow = (label, answered, value) => answered || value ? [[label, date(value)]] : [];

export function Detail({title, sw, items, edit, children}) {
    return <section className="card member-details-card">
        <div className="member-section-heading"><div><h2>{title}</h2><p lang="sw">{sw}</p></div>
            {edit && <a className="btn-secondary" href={edit} aria-label={`Edit ${title}`}><SquarePen aria-hidden="true" /> Edit</a>}
        </div>
        <dl className="member-details-grid">{items.map(([key, value]) => <div key={key}>
            <dt>{key}</dt><dd>{value || "Not provided"}</dd>
        </div>)}</dl>{children}
    </section>;
}

export function PersonalDetails({member, edit}) {
    const p = member.profile;
    return <Detail title="Personal Details" sw="Taarifa binafsi" edit={edit} items={[
        ["Phone", member.phone], ["Email", member.email], ["Gender", member.gender], ["Marital status", member.marital_status],
        ["Date of birth", date(p.date_of_birth)], ["Place of birth", p.birthplace],
    ]} />;
}

export function ChurchDetails({member, edit}) {
    const p = member.profile;
    return <Detail title="Church Information" sw="Usharika wa kanisa" edit={edit} items={[
        ["Church", member.church], ["Jumuiya", member.jumuiya || "Not assigned"],
        ["Baptized", answer(p.is_baptized)], ...dateRow("Baptism date", p.is_baptized, p.baptism_date),
        ["Confirmed", answer(p.is_confirmed)], ...dateRow("Confirmation date", p.is_confirmed, p.confirmation_date),
        ["Interested in volunteering", answer(p.volunteer_interest)],
        ...("demographics" in member ? [["Demographics", member.demographics]] : []),
    ]}><div className="member-group-memberships"><h3>Church Groups</h3><div className="member-group-chips">
        {member.groups.length ? member.groups.map(group => <span key={group} className="member-group-chip">{group}</span>) : "No groups assigned"}
    </div></div></Detail>;
}

export function EducationDetails({member, edit}) {
    const p = member.profile;
    return <Detail title="Education and Work" sw="Elimu na kazi" edit={edit} items={[
        ["Education", p.education], ["Occupation", p.occupation], ["Workplace", p.workplace], ["Skills or profession", p.professional_skills],
    ]} />;
}

export function ResidenceDetails({member, edit}) {
    const p = member.profile;
    return <Detail title="Residence" sw="Mahali anapoishi" edit={edit} items={[
        ["Area", p.residence_area], ["Neighborhood", p.residence_neighborhood], ["Street", p.residence_street],
        ["House number", p.residence_house_number], ["Directions", p.residence_directions],
        ...(p.participates_online_only ? [["Participation", "Online only"]] : []),
    ]} />;
}
