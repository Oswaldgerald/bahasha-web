import React from "react";
import { Plus } from "lucide-react";
import { ADDRESS_FIELDS, EDUCATION_STEP, RESIDENCE_STEP, STEPS, isOptionalStep } from "./steps";
import { Field } from "./fields";
import { ApprovalNote, ProgressHeader, StepActions, StepIntro } from "./layout";

const LAST_STEP = STEPS.length - 1;

function renderFields(fields, context) {
    return fields.map((definition, order) => <Field key={definition.name} definition={definition} context={context} order={order} />);
}

function AddressDetails({ context }) {
    const hasErrors = ADDRESS_FIELDS.some(({ name }) => context.errors[name]);
    return <details className="reg-details" open={hasErrors || undefined}>
        <summary className="reg-ripple">
            <Plus aria-hidden="true" />
            <span><strong>Street and house number</strong><span lang="sw" className="reg-label-sw">{" · "}Barabara na namba ya nyumba</span></span>
        </summary>
        <div className="reg-grid">{renderFields(ADDRESS_FIELDS, context)}</div>
    </details>;
}

function StepPanel({ step, index, active, context, resetKey }) {
    const optionalStep = isOptionalStep(step, context.config);
    const fieldContext = { ...context, optionalStep };
    return <fieldset className="reg-panel" hidden={!active}>
        <StepIntro step={step} optional={optionalStep} />
        <div className="reg-grid" key={resetKey}>{renderFields(step.fields, fieldContext)}</div>
        {index === RESIDENCE_STEP && <AddressDetails context={fieldContext} />}
    </fieldset>;
}

function resetKeyFor(index, skips) {
    return index === EDUCATION_STEP ? skips : 0;
}

export function RegistrationForm({ formRef, state, context, actions }) {
    const { current, direction, notice, busy, skips } = state;
    return <form ref={formRef} className="reg-form" data-direction={direction} noValidate
        onSubmit={actions.submit} onChange={actions.change}>
        <ProgressHeader current={current} />
        {notice && <p className="reg-alert" role="alert">{notice}</p>}
        {STEPS.map((step, index) => <StepPanel key={step.title} step={step} index={index} active={index === current}
            context={context} resetKey={resetKeyFor(index, skips)} />)}
        {current === LAST_STEP && <ApprovalNote />}
        <StepActions current={current} busy={busy} loginUrl={context.config.loginUrl} actions={actions} />
    </form>;
}
