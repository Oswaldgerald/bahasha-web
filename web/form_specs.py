from django import forms
from ninja import Schema


class FieldSpec(Schema):
    """Expose the presentation constraints of a validated Django form field."""

    kind: str
    required: bool
    disabled: bool
    max_length: int | None
    value: str | bool | list[str]
    choices: list[tuple[str, str]]


def form_spec(form, name, field):
    """Serialize widget type, options, and initial value without credentials."""
    widget = field.widget
    value = form[name].value()
    if isinstance(widget, forms.FileInput):
        kind, value = "file", ""
    elif isinstance(widget, forms.PasswordInput):
        kind, value = "password", ""
    elif isinstance(widget, forms.CheckboxInput):
        kind, value = "checkbox", bool(value)
    elif isinstance(widget, forms.SelectMultiple):
        kind, value = "multiple", [str(item) for item in value or []]
    elif isinstance(widget, forms.Select):
        kind = "select"
        if isinstance(field, forms.NullBooleanField):
            value = {True: "true", False: "false"}.get(value, "unknown")
    elif isinstance(widget, forms.Textarea):
        kind = "textarea"
    else:
        kind = widget.attrs.get("type", getattr(widget, "input_type", "text"))
    return {
        "kind": kind, "required": field.required, "disabled": field.disabled,
        "max_length": getattr(field, "max_length", None),
        "value": value if isinstance(value, (bool, list)) else str(value if value is not None else ""),
        "choices": [(str(key), str(label)) for key, label in getattr(widget, "choices", [])],
    }


def error_payload(form):
    """Flatten Django validation errors for display next to React fields."""
    return {"errors": {name: list(messages) for name, messages in form.errors.items()}}
