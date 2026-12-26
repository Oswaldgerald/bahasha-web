import React from "react";
import { ArrowLeft, ArrowRight, Check, Info, Send, ShieldCheck } from "lucide-react";
import { CrossLoader } from "../../shared/ui/crossLoader";
import { EDUCATION_STEP, STEPS } from "./steps";

const PERCENT = 100;

export function stepStatus(index, current) {
    if (index < current) return "done";
    return index === current ? "current" : "upcoming";
}

function StepMarker({ status, index }) {
    return <span className="reg-step-marker" aria-hidden="true">{status === "done" ? <Check /> : index + 1}</span>;
}

function StepItem({ step, index, current, busy, onSelect }) {
    const status = stepStatus(index, current);
    return <li>
        <button type="button" className="reg-step reg-ripple" data-status={status} disabled={busy || index > current}
            aria-current={status === "current" ? "step" : undefined} onClick={() => onSelect(index)}>
            <StepMarker status={status} index={index} />
            <span className="reg-step-text"><span lang={step.titleLang}>{step.title}</span>
                {step.sw && <small lang="sw">{step.sw}</small>}</span>
        </button>
    </li>;
}

export function Sidebar({ current, busy, onSelect, showSteps }) {
    return <aside className="reg-sidebar">
        <div className="reg-sidebar-head">
            <p className="reg-brand">Bahasha</p>
            <h1 id="reg-title">Member registration</h1>
            <p className="reg-sidebar-sw" lang="sw">Usajili wa msharika</p>
        </div>
        {showSteps && <><ol className="reg-steps" aria-label="Registration steps">
            {STEPS.map((step, index) => <StepItem key={step.title} {...{ step, index, current, busy, onSelect }} />)}
        </ol>
        <p className="reg-sidebar-note">
            <ShieldCheck aria-hidden="true" />
            <span>Your church reviews each application before you can sign in.
                <span lang="sw"> Kanisa lako hukagua kila ombi kabla ya kuingia.</span></span>
        </p></>}
    </aside>;
}

export function ProgressHeader({ current }) {
    const position = current + 1;
    const ratio = position / STEPS.length;
    return <div className="reg-progress">
        <p className="reg-progress-text" aria-live="polite">
            <strong>Step {position} of {STEPS.length}</strong>
            <span lang="sw"> · Hatua ya {position} kati ya {STEPS.length}</span>
            <span className="reg-progress-percent" aria-hidden="true">{Math.round(ratio * PERCENT)}%</span>
        </p>
        <div className="reg-progress-bar" aria-hidden="true"><span style={{ transform: `scaleX(${ratio})` }} /></div>
        <div className="reg-segments" aria-hidden="true">
            {STEPS.map((step, index) => <span key={step.title} data-status={stepStatus(index, current)} />)}
        </div>
    </div>;
}

export function StepIntro({ step, optional }) {
    return <>
        <legend tabIndex={-1} className="reg-title" lang={step.titleLang}>{step.title}</legend>
        <p className="reg-intro">{step.intro} <span lang="sw">{step.introSw}</span></p>
        {optional && <p className="reg-banner"><Info aria-hidden="true" />
            <span>Everything on this step is optional. <span lang="sw">Sehemu zote hapa ni hiari.</span></span></p>}
    </>;
}

export function ApprovalNote() {
    return <p className="reg-banner reg-banner-approval">
        <ShieldCheck aria-hidden="true" />
        <span><strong>Church approval required.</strong> You can sign in once your church approves your application.
            <small lang="sw">Utaweza kuingia baada ya kanisa lako kuidhinisha ombi lako.</small></span>
    </p>;
}

function BackButton({ current, busy, loginUrl, onBack }) {
    if (current === 0) {
        return <a className="reg-btn reg-btn-outlined reg-ripple" href={loginUrl}>
            <ArrowLeft aria-hidden="true" /><span>Back to sign in<span lang="sw" className="reg-btn-sw"> · Rudi kuingia</span></span>
        </a>;
    }
    return <button type="button" className="reg-btn reg-btn-outlined reg-ripple" disabled={busy} onClick={onBack}>
        <ArrowLeft aria-hidden="true" /><span>Back<span lang="sw" className="reg-btn-sw"> · Rudi</span></span>
    </button>;
}

function SubmitButton({ busy }) {
    return <button type="submit" className="reg-btn reg-btn-filled reg-ripple" disabled={busy} data-busy={busy}>
        <span>{busy ? "Submitting…" : "Submit registration"}<span lang="sw" className="reg-btn-sw"> · Tuma ombi</span></span>
        {busy ? <CrossLoader /> : <Send aria-hidden="true" />}
    </button>;
}

function ContinueButton({ onContinue }) {
    return <button type="button" className="reg-btn reg-btn-filled reg-ripple" onClick={onContinue}>
        <span>Continue<span lang="sw" className="reg-btn-sw"> · Endelea</span></span>
        <ArrowRight aria-hidden="true" />
    </button>;
}

function NextButton({ current, busy, onContinue }) {
    if (current === STEPS.length - 1) return <SubmitButton busy={busy} />;
    return <ContinueButton onContinue={onContinue} />;
}

export function StepActions({ current, busy, loginUrl, actions }) {
    return <div className="reg-actions">
        <BackButton current={current} busy={busy} loginUrl={loginUrl} onBack={actions.back} />
        <div className="reg-actions-end">
            {current === EDUCATION_STEP && <button type="button" className="reg-btn reg-btn-text reg-ripple" onClick={actions.skip}>
                <span>Skip for now<span lang="sw" className="reg-btn-sw"> · Ruka</span></span>
            </button>}
            <NextButton current={current} busy={busy} onContinue={actions.next} />
        </div>
    </div>;
}
