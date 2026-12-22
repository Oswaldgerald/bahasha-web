from datetime import timedelta
from secrets import randbelow

from django import forms
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from audit_logs.services import create_audit_log
from members.access import manageable_member_for_user
from members.models import ApplicationAccessCode, Member
from users.phone_numbers import normalize_phone_number, split_phone_number
from users.rate_limits import throttle_response
from web.access import member_management_required

CODE_MINUTES = 15
ACCESS_MINUTES = 20
MAX_ATTEMPTS = 5
GRANT_KEY = "pending_application_access"
INVALID_CODE = (
    "The phone number or verification code is invalid, or the code has expired. "
    "Ask your church office for a new verification code."
)


class ApplicationUpdateForm(forms.ModelForm):
    """Allow edits to application details, never identity or account controls."""

    full_name = forms.CharField(max_length=255)

    class Meta:
        model = Member
        fields = (
            "full_name", "gender", "marital_status", "birthplace", "education",
            "occupation", "workplace", "professional_skills", "residence_area",
            "residence_neighborhood", "residence_directions",
        )

    def __init__(self, *args, **kwargs):
        """Prefill the name from the linked user account."""
        super().__init__(*args, **kwargs)
        self.initial["full_name"] = self.instance.user.full_name


def code_digest(member_id, phone, code):
    """Bind a stored code digest to the applicant and registered phone."""
    return salted_hmac("bahasha-application-code", f"{member_id}:{phone}:{code}", algorithm="sha256").hexdigest()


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
    code = f"{randbelow(10**12):012d}"
    ApplicationAccessCode.objects.filter(member=member).delete()
    ApplicationAccessCode.objects.create(
        member=member, digest=code_digest(member.pk, member.user.phone_number, code),
        expires_at=timezone.now() + timedelta(minutes=CODE_MINUTES),
    )
    create_audit_log(user=request.user, church=member.church, action="OTHER",
                     description="Issued a verification code for a pending application.",
                     entity_type="Member", entity_id=member.pk, request=request)
    return JsonResponse({"code": code, "minutes": CODE_MINUTES})


def application_data(member):
    """Serialize status and the pending form's permitted fields."""
    fields = {}
    if member.approval_status == "PENDING":
        form = ApplicationUpdateForm(instance=member)
        for name, field in form.fields.items():
            fields[name] = {
                "label": field.label, "value": form[name].value() or "",
                "required": field.required, "maxLength": getattr(field, "max_length", None),
                "choices": list(field.choices) if isinstance(field, forms.ChoiceField) else [],
            }
    return {"approval": member.get_approval_status_display(), "active": member.is_active, "fields": fields}


@never_cache
@require_POST
@transaction.atomic
def verify_code(request):
    """Exchange a valid code for a limited browser session, not a user login."""
    if request.user.is_authenticated:
        return JsonResponse({"error": "Sign out before using a verification code."}, status=403)
    phone = request.POST.get("phone_number", "").strip()
    code = request.POST.get("code", "").strip().replace(" ", "")
    try:
        if len(phone) > 30 or any(char not in "+0123456789 ()-" for char in phone):
            raise forms.ValidationError(INVALID_CODE)
        parts = split_phone_number(phone) if phone.startswith("+") else ("255", phone)
        phone = normalize_phone_number(*parts)
    except forms.ValidationError:
        phone = ""
    if limited := throttle_response(request, "application_verify", phone):
        return limited
    if not phone or len(code) != 12 or not code.isascii() or not code.isdecimal():
        return JsonResponse({"error": INVALID_CODE}, status=400)

    phone_values = [phone, phone.removeprefix("+")]
    if phone.startswith("+255"):
        phone_values.append("0" + phone[4:])
    matches = list(Member.objects.select_related("user").select_for_update(of=("self", "user")).filter(
        user__phone_number__in=phone_values, approval_status="PENDING",
    ).order_by("pk")[:2])
    member = matches[0] if len(matches) == 1 else None
    record = ApplicationAccessCode.objects.filter(member=member).first() if member else None
    now = timezone.now()
    if not record or record.used_at or record.expires_at <= now or record.attempts >= MAX_ATTEMPTS:
        return JsonResponse({"error": INVALID_CODE}, status=400)
    if not constant_time_compare(record.digest, code_digest(member.pk, member.user.phone_number, code)):
        record.attempts += 1
        record.save(update_fields=["attempts"])
        return JsonResponse({"error": INVALID_CODE}, status=400)
    record.used_at = now
    record.save(update_fields=["used_at"])
    request.session.cycle_key()
    request.session[GRANT_KEY] = {"code_id": record.pk, "member": member.pk, "phone": member.user.phone_number}
    return JsonResponse(application_data(member))


@never_cache
@require_POST
@transaction.atomic
def update_application(request):
    """Save only applicant-editable fields while the application is pending."""
    grant = request.session.get(GRANT_KEY)
    if not grant or request.user.is_authenticated:
        return JsonResponse({"error": "Enter a verification code before updating your application."}, status=403)
    member = Member.objects.select_related("user").select_for_update(of=("self", "user")).filter(
        pk=grant["member"], user__phone_number=grant["phone"],
    ).first()
    cutoff = timezone.now() - timedelta(minutes=ACCESS_MINUTES)
    if not member or not ApplicationAccessCode.objects.filter(pk=grant["code_id"], member=member, used_at__gt=cutoff).exists():
        return JsonResponse({
            "error": "Verification expired. Ask your church office for a new verification code.",
        }, status=403)
    if member.approval_status != "PENDING":
        return JsonResponse({"error": "Your application is no longer pending. Contact your church office."}, status=409)
    form = ApplicationUpdateForm(request.POST, instance=member)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=422)
    member.user.full_name = form.cleaned_data["full_name"]
    member.user.save(update_fields=["full_name", "updated_at"])
    form.save()
    create_audit_log(church=member.church, action="OTHER", description="Applicant updated pending registration details.",
                     entity_type="Member", entity_id=member.pk, request=request)
    return JsonResponse(application_data(member))
