import { STEPS, stepFieldNames } from "./steps";

const CHECK_FIELDS = "Check the highlighted fields. / Kagua sehemu zilizoonyeshwa.";
const UNAVAILABLE = "Registration is unavailable. Refresh the page and try again.";
export const NETWORK_ERROR = "Could not reach Bahasha. Check your connection and try again.";
export const PASSWORD_MISMATCH = {
    password_confirmation: [{ message: "Passwords do not match. Manenosiri hayafanani." }],
};

function isInvalid(field) {
    return field.willValidate && !field.validity.valid;
}

function revealChoices(select) {
    const control = select.closest(".choices");
    control?.setAttribute("aria-invalid", "true");
    control?.focus();
    select.choicesInstance.showDropdown();
}

export function validateStep(form, index) {
    const panel = form.querySelectorAll(".reg-panel")[index];
    const invalid = [...panel.elements].find(isInvalid);
    if (!invalid) return true;
    if (invalid.choicesInstance) revealChoices(invalid);
    else invalid.reportValidity();
    return false;
}

export function passwordsDiffer(data) {
    return data.get("password") !== data.get("password_confirmation");
}

function firstStepWithErrors(errors) {
    return STEPS.findIndex((step, index) => stepFieldNames(index).some((name) => errors[name]));
}

function interpret(response, result) {
    if (response.ok && result.redirect) return { redirect: result.redirect };
    if (response.status === 409 && result.resubmissionVerificationRequired) {
        return { verificationRequired: true };
    }
    if (!result.errors) return { errors: {}, notice: result.error || UNAVAILABLE, step: -1 };
    return {
        errors: result.errors,
        notice: result.errors.__all__?.[0]?.message || CHECK_FIELDS,
        step: firstStepWithErrors(result.errors),
    };
}

async function readJson(response) {
    const isJson = response.headers.get("content-type")?.includes("application/json");
    return isJson ? response.json() : {};
}

export async function sendRegistration(config, data) {
    const response = await fetch(config.submitUrl, {
        method: "POST", headers: { "X-CSRFToken": config.csrfToken }, body: data,
    });
    return interpret(response, await readJson(response));
}
