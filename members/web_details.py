from django import forms
from django.db import transaction
from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

from audit_logs.services import create_audit_log
from members.models import Member
from web.form_specs import FieldSpec, error_payload, form_spec

router = Router(tags=["Users and Accounts"])


class MemberSelfDetailsForm(forms.ModelForm):
    """Let members maintain only their own education, work, and residence."""

    class Meta:
        model = Member
        fields = (
            "education", "occupation", "workplace", "professional_skills",
            "residence_area", "residence_neighborhood", "residence_street",
            "residence_house_number", "residence_directions",
        )


class Error(Schema):
    """An own-details request rejected by the server."""

    detail: str


class Errors(Schema):
    """Own-details validation errors grouped by field."""

    errors: dict[str, list[str]]


class Details(Schema):
    """The member details that their owner may change."""

    fields: dict[str, FieldSpec]


class DetailsInput(Schema):
    """Submitted education, work, and residence details."""

    education: str = ""
    occupation: str = ""
    workplace: str = ""
    professional_skills: str = ""
    residence_area: str = ""
    residence_neighborhood: str = ""
    residence_street: str = ""
    residence_house_number: str = ""
    residence_directions: str = ""


def own_member(user, *, lock=False):
    """Resolve the member record linked to the signed-in account."""
    members = Member.objects.select_for_update() if lock else Member.objects.all()
    member = members.filter(user=user).first()
    if member is None:
        raise HttpError(404, "This account has no member record.")
    return member


def own_details_url(user):
    """Return the details endpoint only for accounts linked to a member."""
    if not Member.objects.filter(user=user).exists():
        return None
    return reverse("web-api-v1:member_own_details")


@router.get("/profile/details/", response={200: Details, 401: Error, 404: Error})
def member_own_details(request):
    """Return the signed-in member's editable details."""
    form = MemberSelfDetailsForm(instance=own_member(request.user))
    return {"fields": {name: form_spec(form, name, field) for name, field in form.fields.items()}}


@router.post("/profile/details/", response={200: Details, 401: Error, 404: Error, 422: Errors})
@transaction.atomic
def member_own_details_update(request, payload: DetailsInput):
    """Save and audit the signed-in member's own details."""
    member = own_member(request.user, lock=True)
    form = MemberSelfDetailsForm(payload.model_dump(), instance=member)
    if not form.is_valid():
        return 422, error_payload(form)
    form.save()
    create_audit_log(
        user=request.user, church=member.church, action="PROFILE_UPDATED",
        description="Member updated their own education, work, and residence details.",
        entity_type="Member", entity_id=member.pk, request=request,
    )
    return {"fields": {name: form_spec(form, name, field) for name, field in form.fields.items()}}
