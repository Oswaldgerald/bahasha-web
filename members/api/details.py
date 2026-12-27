"""Mobile endpoints for the details a member may change without approval."""

from django.db import transaction
from ninja import Router, Schema

from api.common.errors import ApiError
from api.common.schemas import ErrorSchema
from audit_logs.services import create_audit_log
from members.web_details import MemberSelfDetailsForm, own_member
from users.api.auth import member_bearer

router = Router(auth=member_bearer, tags=["member"])
DETAIL_FIELDS = MemberSelfDetailsForm.Meta.fields


class MemberDetailsSchema(Schema):
    """Describe the member's own education, work, and residence."""

    education: str
    occupation: str
    workplace: str
    professional_skills: str
    residence_area: str
    residence_neighborhood: str
    residence_street: str
    residence_house_number: str
    residence_directions: str


class MemberDetailsUpdateSchema(Schema):
    """Accept any subset of the self-service details; omitted ones are kept."""

    education: str | None = None
    occupation: str | None = None
    workplace: str | None = None
    professional_skills: str | None = None
    residence_area: str | None = None
    residence_neighborhood: str | None = None
    residence_street: str | None = None
    residence_house_number: str | None = None
    residence_directions: str | None = None


def details_payload(member):
    """Serialize only the details that their owner may change."""
    return {name: getattr(member, name) for name in DETAIL_FIELDS}


@router.get("/me/details", response={200: MemberDetailsSchema, 401: ErrorSchema, 403: ErrorSchema})
def get_details(request):
    """Return the authenticated member's editable details."""
    return details_payload(request.auth.member)


@router.patch(
    "/me/details",
    response={200: MemberDetailsSchema, 401: ErrorSchema, 403: ErrorSchema, 422: ErrorSchema},
)
@transaction.atomic
def update_details(request, payload: MemberDetailsUpdateSchema):
    """Save and audit the submitted details under the website's form rules."""
    member = own_member(request.auth.user, lock=True)
    values = details_payload(member) | payload.model_dump(exclude_unset=True)
    form = MemberSelfDetailsForm(values, instance=member)
    if not form.is_valid():
        raise ApiError(
            "VALIDATION_ERROR",
            "Your details could not be updated.",
            status=422,
            fields={name: list(messages) for name, messages in form.errors.items()},
        )
    form.save()
    create_audit_log(
        user=request.auth.user, church=member.church, action="PROFILE_UPDATED",
        description="Member updated their own education, work, and residence details in the mobile app.",
        entity_type="Member", entity_id=member.pk, request=request,
    )
    return details_payload(member)
