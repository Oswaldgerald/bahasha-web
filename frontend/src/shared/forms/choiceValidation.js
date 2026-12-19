export function focusInvalidChoice(event) {
    const control = event.currentTarget.closest(".choices");
    if (!control) return;
    event.preventDefault();
    control.setAttribute("aria-invalid", "true");
    control.focus();
}

export function clearChoiceError(event) {
    if (event.currentTarget.validity.valid) {
        event.currentTarget.closest(".choices")?.removeAttribute("aria-invalid");
    }
}
