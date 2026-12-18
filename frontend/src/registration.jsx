import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { STEPS } from "./registration/steps";
import { Sidebar } from "./registration/layout";
import { RegistrationForm } from "./registration/form";
import { NETWORK_ERROR, PASSWORD_MISMATCH, passwordsDiffer, sendRegistration, validateStep } from "./registration/submission";
import { useRipple } from "./registration/ripple";

const LAST_STEP = STEPS.length - 1;
const DATE_FOR = { is_baptized: "baptism_date", is_confirmed: "confirmation_date" };

function withoutKey(key) {
    return (errors) => Object.fromEntries(Object.entries(errors).filter(([name]) => name !== key));
}

function focusLegend(form, index) {
    form.querySelectorAll(".reg-panel legend")[index].focus({ preventScroll: true });
    form.closest(".reg-main")?.scrollIntoView({ block: "start", behavior: "smooth" });
}

function Unavailable({ loginUrl }) {
    return <div className="reg-unavailable">
        <p>Registration is unavailable. Contact your church office.</p>
        <a className="reg-btn reg-btn-outlined" href={loginUrl}>Back to sign in</a>
    </div>;
}

function Registration({ config }) {
    const [current, setCurrent] = useState(0);
    const [direction, setDirection] = useState("forward");
    const [church, setChurch] = useState(config.fixedChurch);
    const [answers, setAnswers] = useState({});
    const [errors, setErrors] = useState({});
    const [notice, setNotice] = useState("");
    const [busy, setBusy] = useState(false);
    const [skips, setSkips] = useState(0);
    const pageRef = useRef(null);
    const formRef = useRef(null);
    const focus = useRef(false);
    useRipple(pageRef);

    function goTo(index) {
        if (index === current) {
            focusLegend(formRef.current, index);
            return;
        }
        focus.current = true;
        setDirection(index > current ? "forward" : "back");
        setCurrent(index);
    }

    useEffect(() => {
        if (!focus.current) return;
        focus.current = false;
        focusLegend(formRef.current, current);
    }, [current]);

    function advance() {
        if (validateStep(formRef.current, current)) goTo(current + 1);
    }

    function applyOutcome(outcome) {
        if (outcome.redirect) {
            window.location.assign(outcome.redirect);
            return;
        }
        setErrors(outcome.errors);
        setNotice(outcome.notice);
        setBusy(false);
        if (outcome.step >= 0) goTo(outcome.step);
    }

    function handleFailure() {
        setNotice(NETWORK_ERROR);
        setBusy(false);
    }

    function submit(event) {
        event.preventDefault();
        if (current < LAST_STEP) {
            advance();
            return;
        }
        if (busy || !validateStep(formRef.current, current)) return;
        const data = new FormData(event.currentTarget);
        if (passwordsDiffer(data)) {
            setErrors(PASSWORD_MISMATCH);
            return;
        }
        setBusy(true);
        setErrors({});
        setNotice("");
        sendRegistration(config, data).then(applyOutcome).catch(handleFailure);
    }

    function change({ target }) {
        if (target.name === "church") {
            setChurch(target.value);
            setErrors(withoutKey("jumuiya"));
        }
        const date = DATE_FOR[target.name];
        if (date) {
            setAnswers((previous) => ({ ...previous, [target.name]: target.value }));
            setErrors(withoutKey(date));
        }
        if (target.validity?.valid) target.closest(".choices")?.removeAttribute("aria-invalid");
    }

    const actions = {
        submit, change, next: advance, back: () => goTo(current - 1),
        skip: () => {
            setSkips((count) => count + 1);
            goTo(current + 1);
        },
    };
    const context = { config, answers, errors, church };
    const state = { current, direction, notice, busy, skips };
    return <div className="reg-page" ref={pageRef}>
        <main className="reg-card" aria-labelledby="reg-title">
            <Sidebar current={current} busy={busy} onSelect={goTo} />
            <section className="reg-main">
                {config.available
                    ? <RegistrationForm formRef={formRef} state={state} context={context} actions={actions} />
                    : <Unavailable loginUrl={config.loginUrl} />}
            </section>
        </main>
        <p className="reg-footer">Bahasha Church Contribution Management System</p>
    </div>;
}

const root = document.getElementById("react-registration");
const data = document.getElementById("registration-data");
if (root && data) createRoot(root).render(<Registration config={JSON.parse(data.textContent)} />);
