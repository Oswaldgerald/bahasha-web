import React, {useState} from "react";
import {VOLUNTEER_AREAS, joinEntries, splitEntries, toggled} from "../../shared/forms/memberOptions";

const OTHER_LIMIT = 120;

export function VolunteerAreas({id, value, onChange, ...aria}) {
    const [entries, setEntries] = useState(() => splitEntries(value, VOLUNTEER_AREAS));
    function change(next) {
        setEntries(next);
        onChange(joinEntries(next.chosen, next.other));
    }
    return <div className="volunteer-areas" role="group" aria-labelledby={id + "-label"}>
        {VOLUNTEER_AREAS.map(([name, sw]) => <label key={name} className="config-checkbox">
            <input type="checkbox" checked={entries.chosen.includes(name)}
                onChange={() => change({...entries, chosen: toggled(entries.chosen, name)})} />
            <span>{name} <small className="field-translation" lang="sw">{sw}</small></span>
        </label>)}
        <input {...aria} id={id} type="text" value={entries.other} maxLength={Math.max(OTHER_LIMIT, value.length)}
            aria-label="Other volunteer area / Eneo lingine" placeholder="Other / Nyingine"
            onChange={event => change({...entries, other: event.target.value})} />
    </div>;
}
