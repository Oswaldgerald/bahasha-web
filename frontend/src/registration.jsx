import React, { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { createRoot } from "react-dom/client";

function firstInvalid(step) {
    return Array.from(step.elements).find((field) => field.willValidate && !field.validity.valid);
}

function report(field) {
    const details = field.closest("details");
    if (details) details.open = true;
    const control = field.closest(".choices");
    if (field.choicesInstance && control) {
        control.setAttribute("aria-invalid", "true");
        control.focus();
        field.choicesInstance.showDropdown();
    } else {
        field.reportValidity();
    }
}

function Label({ children, sw }) {
    return <span>{children}<small lang="sw">{sw}</small></span>;
}

function Registration({ form, steps }) {
    const errorStep = steps.findIndex((step) => step.querySelector(".errorlist"));
    const [current, setCurrent] = useState(Math.max(0, errorStep));
    const focusStep = useRef(errorStep >= 0);
    const pendingInvalid = useRef(null);
    const progress = form.querySelector("[data-registration-progress]");
    const last = current === steps.length - 1;
    const optional = steps[current].hasAttribute("data-optional-step");

    function goTo(index) {
        focusStep.current = true;
        setCurrent(index);
    }

    function advance() {
        const invalid = firstInvalid(steps[current]);
        if (invalid) report(invalid);
        else if (!last) goTo(current + 1);
    }

    function skip() {
        for (const field of steps[current].querySelectorAll("input")) field.value = "";
        advance();
    }

    // Keep Django's fields mounted so uploads, server errors, and native POST are preserved.
    useLayoutEffect(() => {
        const fallback = form.querySelector("[data-registration-fallback]");
        const note = form.querySelector("[data-registration-note]");
        const password = form.elements.password;
        const confirmation = form.elements.password_confirmation;
        const conditions = Array.from(form.querySelectorAll("[data-show-when-yes]"), (container) => ({
            container,
            answer: form.elements[container.dataset.showWhenYes],
            field: container.querySelector("input"),
        }));
        const update = ({ container, answer, field }, showError = false) => {
            container.hidden = answer.value !== "true" && !showError;
            field.disabled = container.hidden;
        };
        const checkPasswords = () => confirmation.setCustomValidity(
            confirmation.value && confirmation.value !== password.value
                ? "Passwords do not match. Manenosiri hayafanani."
                : "",
        );
        const onChange = ({ target }) => {
            for (const condition of conditions) {
                if (target === condition.answer) update(condition);
            }
            if (target.validity?.valid) target.closest(".choices")?.removeAttribute("aria-invalid");
        };
        const onInput = ({ target }) => {
            if (target === password || target === confirmation) checkPasswords();
        };
        const onSubmit = (event) => {
            if (!last) {
                event.preventDefault();
                advance();
                return;
            }
            checkPasswords();
            for (const [index, step] of steps.entries()) {
                const invalid = firstInvalid(step);
                if (!invalid) continue;
                event.preventDefault();
                if (index === current) report(invalid);
                else {
                    pendingInvalid.current = invalid;
                    goTo(index);
                }
                return;
            }
        };

        form.noValidate = true;
        fallback.hidden = true;
        note.hidden = !last;
        steps.forEach((step, index) => { step.hidden = index !== current; });
        conditions.forEach((item) => update(item, Boolean(item.container.querySelector(".errorlist")) && !item.field.disabled && !item.container.hidden));
        form.addEventListener("change", onChange);
        form.addEventListener("input", onInput);
        form.addEventListener("submit", onSubmit);

        if (focusStep.current) {
            focusStep.current = false;
            const heading = steps[current].querySelector("legend");
            heading.tabIndex = -1;
            heading.focus({ preventScroll: true });
            progress.scrollIntoView({ block: "start" });
        }
        if (pendingInvalid.current) {
            report(pendingInvalid.current);
            pendingInvalid.current = null;
        }
        return () => {
            form.removeEventListener("change", onChange);
            form.removeEventListener("input", onInput);
            form.removeEventListener("submit", onSubmit);
        };
    }, [current]);

    return <>
        {createPortal(
            <div className="auth-registration-progress">
                <p className="auth-registration-status" aria-live="polite" aria-atomic="true">
                    <strong>Step {current + 1} of {steps.length}</strong>
                    <span lang="sw">Hatua ya {current + 1} kati ya {steps.length}</span>
                </p>
                <progress value={current + 1} max={steps.length} aria-label="Registration progress" />
            </div>,
            progress
        )}
            <div className="auth-registration-actions">
                {current === 0
                    ? <a className="btn-secondary" href={form.dataset.loginUrl}><Label sw="Rudi kuingia">Back to sign in</Label></a>
                    : <button type="button" className="btn-secondary" onClick={() => goTo(current - 1)}><Label sw="Rudi">Back</Label></button>}
                {optional && <button type="button" className="btn-secondary" onClick={skip}><Label sw="Ruka">Skip</Label></button>}
                {last
                    ? <button type="submit" className="btn-primary" key="submit"><Label sw="Tuma ombi">Submit registration</Label></button>
                    : <button type="button" className="btn-primary" key="continue" onClick={advance}><Label sw="Endelea">Continue</Label></button>}
            </div>
    </>;
}

const form = document.querySelector("[data-registration]");
if (form) {
    const steps = Array.from(form.querySelectorAll("[data-registration-step]"));
    createRoot(form.querySelector("[data-registration-controls]")).render(<Registration form={form} steps={steps} />);
}
