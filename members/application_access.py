import logging
from datetime import timedelta
from secrets import randbelow

from django import forms
from django.conf import settings
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, get_random_string, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from audit_logs.services import create_audit_log
from members.access import manageable_member_for_user
from members.models import ApplicationAccessCode, Member
from members.resubmission import GRANT_KEY as RESUBMISSION_GRANT_KEY, can_resubmit, rejection_version
from members.web_details import MemberSelfDetailsForm
from users.phone_numbers import normalize_phone_number, split_phone_number
from users.rate_limits import throttle_response
from web.access import member_management_required

logger = logging.getLogger(__name__)
OFFICE = ApplicationAccessCode.Channel.OFFICE
EMAIL = ApplicationAccessCode.Channel.EMAIL
CODE_MINUTES = 15
ACCESS_MINUTES = 20
RESEND_SECONDS = 60
MAX_ATTEMPTS = 5
GRANT_KEY = "pending_application_access"
INVALID_CODE = (
    "The search details or verification code are invalid, or the code has expired. "
    "Request a new verification code and try again."
)
EMAIL_REQUESTED = (
    "If a matching record has an email on file, a verification code will be sent there. "
    "Codes are sent at most once a minute, so if none arrives, wait a minute and request another."
)


class ApplicationUpdateForm(forms.ModelForm):
    """Allow edits to application details, never identity or account controls."""

    full_name = forms.CharField(max_length=255)

    class Meta:
        model = Member
        fields = (
            "full_name", "gender", "marital_status", "birthplace", "education",
            "occupation", "workplace", "professional_skills", "residence_area",
            "residence_neighborhood", "residence_street", "residence_house_number",
            "residence_directions",
        )

    def __init__(self, *args, **kwargs):
        """Prefill the name from the linked user account."""
        super().__init__(*args, **kwargs)
        self.initial["full_name"] = self.instance.user.full_name


def code_digest(member, code, channel):
    """Bind a code to the applicant and their current registered contact."""
    key = "bahasha-application-code"
    value = f"{member.pk}:{member.user.phone_number}:{code}"
    if channel == EMAIL:
        key += "-email"
        value += f":{member.user.email}"
        if member.approval_status == "REJECTED":
            value += f":rejected:{rejection_version(member)}"
    return salted_hmac(key, value, algorithm="sha256").hexdigest()


def create_code(member, channel):
    """Replace the code for this channel while the member row is locked."""
    code = f"{randbelow(10**12):012d}"
    ApplicationAccessCode.objects.filter(member=member, channel=channel).delete()
    record = ApplicationAccessCode.objects.create(
        member=member, channel=channel, digest=code_digest(member, code, channel),
        expires_at=timezone.now() + timedelta(minutes=CODE_MINUTES),
    )
    return record, code


def phone_from_request(request):
    """Return the normalized lookup phone, or empty if it is invalid."""
    phone = request.POST.get("phone_number", "").strip()
    if len(phone) > 30 or any(char not in "+0123456789 ()-" for char in phone):
        return ""
    try:
        parts = split_phone_number(phone) if phone.startswith("+") else ("255", phone)
        return normalize_phone_number(*parts)
    except forms.ValidationError:
        return ""


def lookup_identifier(request, channel):
    """Accept exactly one identifier; only email can verify a Bahasha number."""
    if request.POST.get("purpose") == "resubmission":
        if channel == EMAIL and not request.POST.get("bahasha_number", "").strip():
            try:
                phone = normalize_phone_number(request.POST.get("phone_country_code"), request.POST.get("phone_number"))
                return "phone_number", phone
            except forms.ValidationError:
                pass
        return "", ""
    number = request.POST.get("bahasha_number", "").strip()
    if number:
        if channel == EMAIL and len(number) <= 100 and not request.POST.get("phone_number", "").strip():
            return "bahasha_number", number
        return "", ""
    return "phone_number", phone_from_request(request)


def matching_member(kind, value, channel):
    """Lock an unambiguous match for the requested verification channel."""
    members = Member.objects.select_related("user").select_for_update(of=("self", "user"))
    if channel == OFFICE:
        members = members.filter(approval_status="PENDING")
    if kind == "bahasha_number":
        members = members.filter(bahasha_number__iexact=value)
    else:
        phones = [value, value.removeprefix("+")]
        if value.startswith("+255"):
            phones.append("0" + value[4:])
        members = members.filter(user__phone_number__in=phones)
    matches = list(members.order_by("pk")[:2])
    return matches[0] if len(matches) == 1 else None


def deliverable_address(member):
    """Return the member's email on file, or empty if it cannot receive a code."""
    address = member.user.email if member else ""
    try:
        validate_email(address)
    except forms.ValidationError:
        return ""
    return address


@transaction.atomic
def reserve_email_code(kind, value, *, resubmission=False):
    """Create a code to email, or None without a recipient or during the resend wait."""
    member = matching_member(kind, value, EMAIL)
    if resubmission and (not member or member.approval_status != "REJECTED" or not can_resubmit(member)):
        return None
    address = deliverable_address(member)
    if not address:
        return None
    newest_expiry = timezone.now() + timedelta(minutes=CODE_MINUTES) - timedelta(seconds=RESEND_SECONDS)
    if ApplicationAccessCode.objects.filter(
        member=member, channel=EMAIL, expires_at__gt=newest_expiry,
    ).exists():
        return None
    record, code = create_code(member, EMAIL)
    return record, code, address


def deliver_code(record, code, address):
    """Email the code, discarding it if delivery fails."""
    try:
        sent = send_mail(
            "Bahasha verification code / Msimbo wa uthibitisho",
            f"Your verification code is {code}. It expires in {CODE_MINUTES} minutes.\n"
            "Use it on the Bahasha registration page. If you did not request it, ignore this email.\n\n"
            f"Msimbo wako wa uthibitisho ni {code}. Unaisha baada ya dakika {CODE_MINUTES}.\n"
            "Tumia msimbo huu kwenye ukurasa wa usajili wa Bahasha.",
            None, [address],
        )
    except OSError:
        sent = 0
    if not sent:
        logger.warning("Could not deliver a membership verification email.")
        ApplicationAccessCode.objects.filter(pk=record.pk, used_at__isnull=True).delete()


@never_cache
@require_POST
def email_code(request):
    """Deliver a code only to the matching member's email on file."""
    if not settings.APPLICATION_EMAIL_VERIFICATION:
        return JsonResponse({"error": "Email verification is not available."}, status=404)
    if request.user.is_authenticated:
        return JsonResponse({"error": "Sign out before requesting a verification code."}, status=403)
    kind, value = lookup_identifier(request, EMAIL)
    if limited := throttle_response(request, "application_email", f"{kind}:{value}" if value else ""):
        return limited
    if not value:
        return JsonResponse({"error": "Enter a valid Bahasha number or registered phone number."}, status=400)
    if reserved := reserve_email_code(kind, value, resubmission=request.POST.get("purpose") == "resubmission"):
        deliver_code(*reserved)
    return JsonResponse({"message": EMAIL_REQUESTED, "retryAfter": RESEND_SECONDS}, status=202)


@never_cache
@require_POST
@member_management_required
@transaction.atomic
def issue_code(request, member_id):
    """Issue a replacement code after staff have verified the applicant."""
    member = manageable_member_for_user(request.user, member_id, lock=True)
    if member.approval_status != "PENDING":
        return JsonResponse({"error": "This application is no longer pending."}, status=409)
    if request.POST.get("identity_verified") != "yes":
        return JsonResponse({"error": "Confirm that you verified the applicant’s identity."}, status=400)
    if limited := throttle_response(request, "application_issue", str(member.pk)):
        return limited
    _, code = create_code(member, OFFICE)
    create_audit_log(user=request.user, church=member.church, action="OTHER",
                     description="Issued a verification code for a pending application.",
                     entity_type="Member", entity_id=member.pk, request=request)
    return JsonResponse({"code": code, "minutes": CODE_MINUTES})


def application_data(member):
    """Serialize status and the fields this verified member may edit."""
    fields = {}
    if member.approval_status == "PENDING":
        form = ApplicationUpdateForm(instance=member)
    elif member.approval_status == "APPROVED" and member.is_active and member.user.is_active:
        form = MemberSelfDetailsForm(instance=member)
    else:
        form = None
    if form is not None:
        for name, field in form.fields.items():
            fields[name] = {
                "label": field.label, "value": form[name].value() or "",
                "required": field.required, "maxLength": getattr(field, "max_length", None),
                "choices": list(field.choices) if isinstance(field, forms.ChoiceField) else [],
            }
    return {
        "number": member.bahasha_number, "approval": member.get_approval_status_display(),
        "active": member.is_active, "fields": fields,
    }


@never_cache
@require_POST
@transaction.atomic
def verify_code(request):
    """Exchange a valid code for a limited browser session, not a user login."""
    if request.user.is_authenticated:
        return JsonResponse({"error": "Sign out before using a verification code."}, status=403)
    channel = request.POST.get("channel", OFFICE)
    kind, value = lookup_identifier(request, channel)
    code = request.POST.get("code", "").strip().replace(" ", "")
    if limited := throttle_response(request, "application_verify", f"{kind}:{value}" if value else ""):
        return limited
    if not value or len(code) != 12 or not code.isascii() or not code.isdecimal():
        return JsonResponse({"error": INVALID_CODE}, status=400)
    if channel != OFFICE and (channel != EMAIL or not settings.APPLICATION_EMAIL_VERIFICATION):
        return JsonResponse({"error": INVALID_CODE}, status=400)
    member = matching_member(kind, value, channel)
    resubmission = request.POST.get("purpose") == "resubmission"
    if resubmission and (not member or member.approval_status != "REJECTED" or not can_resubmit(member)):
        return JsonResponse({"error": INVALID_CODE}, status=400)
    record = ApplicationAccessCode.objects.filter(member=member, channel=channel).first() if member else None
    now = timezone.now()
    if not record or record.used_at or record.expires_at <= now or record.attempts >= MAX_ATTEMPTS:
        return JsonResponse({"error": INVALID_CODE}, status=400)
    if not constant_time_compare(record.digest, code_digest(member, code, channel)):
        record.attempts += 1
        record.save(update_fields=["attempts"])
        return JsonResponse({"error": INVALID_CODE}, status=400)
    record.used_at = now
    record.save(update_fields=["used_at"])
    request.session.cycle_key()
    if resubmission:
        request.session[RESUBMISSION_GRANT_KEY] = {
            "member": member.pk, "phone": member.user.phone_number, "email": member.user.email,
            "rejection": rejection_version(member), "verified_at": now.timestamp(),
        }
        return JsonResponse({"verified": True})
    grant = {"code_id": record.pk, "member": member.pk, "phone": member.user.phone_number,
             "approval": member.approval_status}
    if channel == EMAIL:
        grant["email"] = member.user.email
        grant["verified_at"] = now.timestamp()
        grant["edit_token"] = get_random_string(32)
    if member.approval_status == "PENDING" or (
        channel == EMAIL and member.approval_status == "APPROVED" and member.is_active and member.user.is_active
    ):
        request.session[GRANT_KEY] = grant
    else:
        request.session.pop(GRANT_KEY, None)
    return JsonResponse(application_data(member) | {"editToken": grant.get("edit_token")})


def grant_is_current(grant, member):
    """Check a recent verification; a newer email code does not end an earlier session."""
    cutoff = timezone.now() - timedelta(minutes=ACCESS_MINUTES)
    if "email" not in grant:
        return ApplicationAccessCode.objects.filter(
            pk=grant["code_id"], member=member, used_at__gt=cutoff,
        ).exists()
    return (
        settings.APPLICATION_EMAIL_VERIFICATION
        and member.user.email == grant["email"]
        and grant.get("verified_at", 0) > cutoff.timestamp()
    )


@never_cache
@require_POST
@transaction.atomic
def update_application(request):
    """Save permitted fields while the verified membership state still matches."""
    grant = request.session.get(GRANT_KEY)
    if not grant or request.user.is_authenticated:
        return JsonResponse({"error": "Enter a verification code before updating your application."}, status=403)
    if "edit_token" in grant and not constant_time_compare(grant["edit_token"], request.POST.get("edit_token", "")):
        return JsonResponse({"error": "Verify this membership again before editing its details."}, status=403)
    member = Member.objects.select_related("user").select_for_update(of=("self", "user")).filter(
        pk=grant["member"], user__phone_number=grant["phone"],
    ).first()
    if not member or not grant_is_current(grant, member):
        return JsonResponse({
            "error": "Verification expired. Request a new verification code.",
        }, status=403)
    approval = grant.get("approval", "PENDING")
    if member.approval_status != approval:
        return JsonResponse({"error": "Your membership status changed. Verify again to edit your details."}, status=409)
    pending = approval == "PENDING"
    if not pending and not (
        approval == "APPROVED" and "email" in grant and member.is_active and member.user.is_active
    ):
        return JsonResponse({"error": "This membership cannot be edited here."}, status=403)
    form_type = ApplicationUpdateForm if pending else MemberSelfDetailsForm
    form = form_type(request.POST, instance=member)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=422)
    if pending:
        member.user.full_name = form.cleaned_data["full_name"]
        member.user.save(update_fields=["full_name", "updated_at"])
    form.save()
    create_audit_log(user=None if pending else member.user, church=member.church,
                     action="OTHER" if pending else "PROFILE_UPDATED",
                     description="Applicant updated pending registration details." if pending
                     else "Member updated education, work, and residence after email verification.",
                     entity_type="Member", entity_id=member.pk, request=request)
    return JsonResponse(application_data(member) | {"editToken": grant.get("edit_token")})
