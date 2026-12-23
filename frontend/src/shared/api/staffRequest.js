export function csrfToken() {
    return document.querySelector("#staff-csrf input").value;
}

export async function staffRequest(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401 && !options?.signal?.aborted) {
        window.location.assign(document.getElementById("staff-root").dataset.loginUrl);
    }
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw Object.assign(new Error(typeof result.detail === "string" ? result.detail : "The request could not be completed."), {result});
    }
    return result;
}
