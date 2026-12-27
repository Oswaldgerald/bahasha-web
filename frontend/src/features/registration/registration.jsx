import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ContactRound, UserPlus } from "lucide-react";
import { withoutStaleDateErrors } from "../../shared/forms/memberDates";
import { STEPS } from "./steps";
import { Sidebar } from "./layout";
import { RegistrationForm } from "./form";
import { NETWORK_ERROR, PASSWORD_MISMATCH, passwordsDiffer, sendRegistration, validateStep } from "./submission";
import { useRipple } from "./ripple";
import { MembershipLookup } from "./membershipLookup";
import { ResubmissionVerification } from "./resubmissionVerification";

const LAST_STEP = STEPS.length - 1;
const DETAIL_FOR = { is_baptized: "baptism_date", is_confirmed: "confirmation_date", volunteer_interest: "church_groups" };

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
    const [tab, setTab] = useState(() => config.signedIn ||
        new URLSearchParams(window.location.search).get("tab") === "existing" ? "existing" : "new");
    const [current, setCurrent] = useState(0);
    const [direction, setDirection] = useState("forward");
    const [church, setChurch] = useState(config.fixedChurch);
    const [answers, setAnswers] = useState({});
    const [errors, setErrors] = useState({});
    const [notice, setNotice] = useState("");
    const [busy, setBusy] = useState(false);
    const [resubmission, setResubmission] = useState(null);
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

    function applyOutcome(outcome, data) {
        if (outcome.redirect) {
            window.location.assign(outcome.redirect);
            return;
        }
        if (outcome.verificationRequired && config.emailApplicationCodeUrl) {
            setResubmission(data);
            setBusy(false);
            return;
        }
        setErrors(outcome.errors);
        setNotice(outcome.notice || "Email verification is unavailable. Contact your church office.");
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
        submitData(data);
    }

    function submitData(data) {
        setBusy(true);
        setErrors({});
        setNotice("");
        sendRegistration(config, data).then(outcome => applyOutcome(outcome, data)).catch(handleFailure);
    }

    function answer(name, value) {
        const detail = DETAIL_FOR[name];
        if (!detail) return;
        setAnswers((previous) => ({ ...previous, [name]: value }));
        setErrors(withoutKey(detail));
    }

    function changeDate(name, value) {
        setAnswers((previous) => ({ ...previous, [name]: value }));
        setErrors((previous) => withoutStaleDateErrors(previous, name));
    }

    function change({ target }) {
        if (target.name === "church") {
            setChurch(target.value);
            setErrors(withoutKey("jumuiya"));
        }
        answer(target.name, target.value);
        if (target.validity?.valid) target.closest(".choices")?.removeAttribute("aria-invalid");
    }

    const actions = {
        submit, change, next: advance, back: () => goTo(current - 1),
        skip: () => {
            setSkips((count) => count + 1);
            goTo(current + 1);
        },
    };
    const context = { config, answers, errors, church, answer, changeDate };
    const state = { current, direction, notice, busy, skips };
    const tabs = config.signedIn ? [["existing", "Existing Member", ContactRound]]
        : [["new", "New Registration", UserPlus], ["existing", "Existing Member", ContactRound]];
    return <div className="reg-page" ref={pageRef}>
        <main className="reg-card" aria-labelledby="reg-title">
            <Sidebar current={current} busy={busy} onSelect={goTo} showSteps={tab === "new" && config.available && !resubmission} />
            <section className="reg-main">
                <div className="reg-entry-tabs" role="tablist" aria-label="Registration options"
                    onKeyDown={event => {
                        if (busy || tabs.length < 2 || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
                        event.preventDefault();
                        const next = event.key === "Home" ? "new" : event.key === "End" ? "existing" : tab === "new" ? "existing" : "new";
                        setTab(next);
                        document.getElementById(`reg-tab-${next}`).focus();
                    }}>
                    {tabs.map(([key, label, Icon]) => <button key={key} type="button" role="tab"
                        disabled={busy && key !== tab} id={`reg-tab-${key}`} aria-controls={`reg-entry-${key}`}
                        aria-selected={tab === key} tabIndex={tab === key ? 0 : -1} onClick={() => setTab(key)}>
                        <Icon aria-hidden="true" />{label}
                    </button>)}
                </div>
                {!config.signedIn && <div id="reg-entry-new" role="tabpanel" aria-labelledby="reg-tab-new" hidden={tab !== "new"}>
                    {config.available
                        ? <>
                            <div hidden={Boolean(resubmission)}>
                                <RegistrationForm formRef={formRef} state={state} context={context} actions={actions} />
                            </div>
                            {resubmission && <ResubmissionVerification config={config} registration={resubmission}
                                onCancel={() => setResubmission(null)} onVerified={() => {
                                    setResubmission(null);
                                    submitData(resubmission);
                                }} />}
                        </>
                        : <Unavailable loginUrl={config.loginUrl} />}
                </div>}
                <div id="reg-entry-existing" role="tabpanel" aria-labelledby="reg-tab-existing" hidden={tab !== "existing"}>
                    <MembershipLookup config={config} />
                </div>
            </section>
        </main>
        <p className="reg-footer">Bahasha Church Contribution Management System</p>
    </div>;
}

const root = document.getElementById("react-registration");
const data = document.getElementById("registration-data");
if (root && data) createRoot(root).render(<Registration config={JSON.parse(data.textContent)} />);
