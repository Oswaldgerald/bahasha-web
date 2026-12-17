(() => {
    const form = document.querySelector("[data-registration]");
    if (!form) return;

    const steps = [...form.querySelectorAll("[data-registration-step]")];
    const progress = form.querySelector("[data-registration-progress]");
    const status = form.querySelector("[data-registration-status]");
    const statusSw = form.querySelector("[data-registration-status-sw]");
    const back = form.querySelector("[data-registration-back]");
    const next = form.querySelector("[data-registration-next]");
    const skip = form.querySelector("[data-registration-skip]");
    const submit = form.querySelector("[data-registration-submit]");
    const exit = form.querySelector("[data-registration-exit]");
    const note = form.querySelector("[data-registration-note]");
    const password = form.elements.password;
    const confirmation = form.elements.password_confirmation;
    let current = 0;

    function showStep(index, focus = true) {
        current = index;
        const last = index === steps.length - 1;
        steps.forEach((step, position) => { step.hidden = position !== index; });
        back.hidden = index === 0;
        exit.hidden = index !== 0;
        next.hidden = last;
        skip.hidden = !steps[index].hasAttribute("data-optional-step");
        submit.hidden = !last;
        note.hidden = !last;
        status.textContent = `Step ${index + 1} of ${steps.length}`;
        statusSw.textContent = `Hatua ya ${index + 1} kati ya ${steps.length}`;
        progress.querySelector("progress").value = index + 1;
        if (focus) {
            const heading = steps[index].querySelector("legend");
            heading.tabIndex = -1;
            heading.focus({ preventScroll: true });
            progress.scrollIntoView({ block: "start" });
        }
    }

    function firstInvalid(step) {
        return [...step.elements].find((field) => field.willValidate && !field.validity.valid);
    }

    function report(field) {
        const details = field.closest("details");
        if (details) details.open = true;
        if (field.choicesInstance) {
            const control = field.closest(".choices");
            control?.setAttribute("aria-invalid", "true");
            control?.focus();
            field.choicesInstance.showDropdown();
            return;
        }
        field.reportValidity();
    }

    function advance() {
        const invalid = firstInvalid(steps[current]);
        if (invalid) report(invalid);
        else if (current < steps.length - 1) showStep(current + 1);
    }

    function checkPasswords() {
        confirmation.setCustomValidity(
            confirmation.value && confirmation.value !== password.value
                ? "Passwords do not match. Manenosiri hayafanani."
                : ""
        );
    }

    form.querySelectorAll("[data-show-when-yes]").forEach((container) => {
        const answer = form.elements[container.dataset.showWhenYes];
        const date = container.querySelector("input");
        const update = (showError = false) => {
            const visible = answer.value === "true" || showError;
            container.hidden = !visible;
            date.disabled = !visible;
        };
        update(Boolean(container.querySelector(".errorlist")));
        answer.addEventListener("change", () => update());
    });

    form.noValidate = true;
    progress.querySelector("progress").max = steps.length;
    progress.hidden = false;
    next.addEventListener("click", advance);
    skip.addEventListener("click", () => {
        const step = steps[current];
        if (!step.hasAttribute("data-optional-step")) return;
        for (const field of step.querySelectorAll("input")) field.value = "";
        advance();
    });
    back.addEventListener("click", () => showStep(current - 1));
    password.addEventListener("input", checkPasswords);
    confirmation.addEventListener("input", checkPasswords);
    form.addEventListener("change", (event) => {
        if (event.target.validity?.valid) {
            event.target.closest(".choices")?.removeAttribute("aria-invalid");
        }
    });
    form.addEventListener("submit", (event) => {
        if (current < steps.length - 1) {
            event.preventDefault();
            advance();
            return;
        }
        checkPasswords();
        for (const [index, step] of steps.entries()) {
            const invalid = firstInvalid(step);
            if (invalid) {
                event.preventDefault();
                if (index !== current) showStep(index);
                report(invalid);
                return;
            }
        }
    });

    const errorStep = steps.findIndex((step) => step.querySelector(".errorlist"));
    showStep(Math.max(0, errorStep), errorStep >= 0);
})();
