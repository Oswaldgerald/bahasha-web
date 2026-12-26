import {csrfToken, staffRequest} from "../../shared/api/staffRequest";
import {sections} from "./memberFields";

function appendValue(payload, key, value) {
    if (Array.isArray(value)) value.forEach(item => payload.append(key, item));
    else if (typeof value !== "boolean") payload.append(key, value);
    else if (value) payload.append(key, "on");
}

export function memberPayload(fields, values, photo) {
    const payload = new FormData();
    Object.entries(values).filter(([key]) => !fields[key].disabled && fields[key].kind !== "file")
        .forEach(([key, value]) => appendValue(payload, key, value));
    if (photo) payload.append("profile_picture", photo);
    return payload;
}

export function sendMember(url, body) {
    return staffRequest(url, {method: "POST", headers: {"X-CSRFToken": csrfToken()}, body});
}

export function sectionWithErrors(messages) {
    if (messages.profile_picture) return 0;
    return sections.findIndex(([, , , definitions]) => definitions.some(([name]) => messages[name]));
}

// Ask the server about the sections before `end` and ignore those not reached yet.
export async function checkSections({url, fields, values, photo, end}) {
    const names = new Set(sections.slice(0, end).flatMap(([, , , definitions]) => definitions.map(([name]) => name)));
    const reached = Object.fromEntries(Object.entries(values).filter(([name]) => names.has(name)));
    names.add("profile_picture");
    const {errors} = await sendMember(url, memberPayload(fields, reached, photo));
    return Object.fromEntries(Object.entries(errors).filter(([name]) => names.has(name)));
}
