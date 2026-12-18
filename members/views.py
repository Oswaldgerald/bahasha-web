from .models import Member

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from annual_targets.models import MemberAnnualTarget
from audit_logs.services import create_audit_log
from churches.models import ChurchGroup
from contributions.models import Contribution
from jumuiya.models import Jumuiya
from users.profile_pictures import profile_picture_response
from members.access import (
    can_manage_member_account,
    manageable_member_for_user,
    member_queryset_for_user,
    require_member_csv_access,
)
from members.services import MemberAlreadyReviewed, review_member
from .csv_io import (
    MemberCsvError,
    MemberCsvImportError,
    import_members_csv,
    write_members_csv,
)
from .forms import MemberCreateForm, MemberCsvUploadForm, MemberEditForm, MemberRegistrationForm
from web.access import (
    FINANCE_MANAGEMENT_ROLES,
    member_management_required,
    scope_queryset_to_church,
)


@never_cache
@require_GET
def member_registration(request):
    """Serve the React registration shell with current public form choices."""
    if request.user.is_authenticated:
        return redirect("web_profile")
    form = MemberRegistrationForm()
    choices = {}
    for name, field in form.fields.items():
        if hasattr(field.widget, "choices") and not field.disabled:
            choices[name] = [[str(value), str(label)] for value, label in field.widget.choices]
    return render(request, "members/register.html", {"registration_data": {
        "available": form.has_active_church,
        "fields": {
            name: {
                "required": field.required,
                "maxLength": getattr(field, "max_length", None),
                "searchHint": field.widget.attrs.get("data-search-placeholder"),
            }
            for name, field in form.fields.items() if not field.disabled
        },
        "choices": choices,
        "countryCode": str(form["phone_country_code"].value() or ""),
        "csrfToken": get_token(request),
        "submitUrl": reverse("web_member_registration_create"),
        "loginUrl": reverse("login"),
    }})


@never_cache
@require_POST
def member_registration_create(request):
    """Validate a public multipart submission and create a pending member."""
    if request.user.is_authenticated:
        return JsonResponse({"error": "You are already signed in."}, status=403)
    form = MemberRegistrationForm(request.POST, request.FILES)
    if not form.has_active_church:
        return JsonResponse({"error": "Registration is unavailable. Contact your church office."}, status=409)
    if form.is_valid():
        try:
            with transaction.atomic():
                member = form.save()
                create_audit_log(
                    user=member.user, church=member.church, action="MEMBER_CREATED",
                    description="Member submitted a registration for approval.",
                    entity_type="Member", entity_id=member.pk, request=request,
                )
        except (IntegrityError, ValidationError):
            form.add_error(None, "Registration could not be saved. Contact your church office if you already have an account.")
        else:
            request.session["member_registration_submitted"] = True
            return JsonResponse({"redirect": reverse("member_registration_complete")}, status=201)
    return JsonResponse({"errors": form.errors.get_json_data()}, status=422)


def member_registration_complete(request):
    """Show the confirmation only after a successful submission."""
    if not request.session.pop("member_registration_submitted", False):
        return redirect("member_registration")
    return render(request, "members/registration_complete.html")


@member_management_required
def member_card(request, member_id):
    """Render a compact member card used by list and detail interfaces."""

    member = get_object_or_404(member_queryset_for_user(request.user), id=member_id)

    return render(request, "members/card.html", {"member": member})


@never_cache
@member_management_required
def member_list(request):
    """Host the React member directory."""
    return render(request, "members/react.html")


@never_cache
@member_management_required
def member_approvals(request):
    """Host the React member approval queue."""
    return render(request, "members/react.html", {"approval_queue": True})


@member_management_required
def member_csv_import(request):
    """Validate and import a UTF-8 member CSV as one transactional operation."""

    require_member_csv_access(request.user)
    import_errors = []
    if request.method == "POST":
        form = MemberCsvUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                result = import_members_csv(form.cleaned_data["file"], request.user)
            except MemberCsvImportError as error:
                import_errors = error.errors
            except MemberCsvError as error:
                form.add_error("file", str(error))
            else:
                create_audit_log(
                    user=request.user,
                    church=request.user.church,
                    action="OTHER",
                    description=f"Imported {result.imported_count} members from CSV.",
                    entity_type="Member CSV Import",
                    request=request,
                )
                messages.success(
                    request,
                    f"{result.imported_count} members imported successfully.",
                )
                return redirect("web_members")
    else:
        form = MemberCsvUploadForm()

    return render(
        request,
        "members/csv_import.html",
        {"form": form, "import_errors": import_errors},
    )


@member_management_required
def member_csv_export(request):
    """Stream authorized member records as a spreadsheet-safe CSV file."""

    require_member_csv_access(request.user)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="bahasha-members.csv"'
    response.write("\ufeff")
    members = member_queryset_for_user(request.user).order_by("user__full_name")
    write_members_csv(response, members)
    return response


@member_management_required
def member_csv_template(request):
    """Download an empty member import template with canonical headers."""

    require_member_csv_access(request.user)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="member-import-template.csv"'
    response.write("\ufeff")
    write_members_csv(response, [])
    return response


@member_management_required
def member_jumuiya_options(request):
    """Return Jumuiya options for the selected authorized church."""

    church_id = request.GET.get("church_id")
    if not church_id or not church_id.isascii() or not church_id.isdecimal() or len(church_id) >= 19:
        return JsonResponse({"options": [], "groups": []})

    jumuiya = Jumuiya.objects.filter(church_id=church_id, is_active=True)
    church_groups = ChurchGroup.objects.filter(church_id=church_id, is_active=True)
    jumuiya = scope_queryset_to_church(jumuiya, request.user)
    church_groups = scope_queryset_to_church(church_groups, request.user)

    return JsonResponse(
        {
            "options": [
                {"value": item.id, "label": item.name}
                for item in jumuiya.order_by("name")
            ],
            "groups": [
                {"value": group.id, "label": f"{group.get_kind_display()} - {group.name}"}
                for group in church_groups.order_by("kind", "name", "pk")
            ],
        }
    )


@member_management_required
@require_POST
def approve_member(request, member_id):
    """Approve a pending member and record the administrative action."""

    try:
        member = review_member(request, member_id, approved=True)
    except MemberAlreadyReviewed as exc:
        messages.warning(request, str(exc))
    else:
        messages.success(request, f"{member.user.full_name} approved successfully.")

    return redirect("web_member_approvals" if request.POST.get("from_approvals") == "1" else "web_members")


@member_management_required
@require_POST
def reject_member(request, member_id):
    """Reject a pending member and revoke mobile eligibility."""

    try:
        member = review_member(request, member_id, approved=False)
    except MemberAlreadyReviewed as exc:
        messages.warning(request, str(exc))
    else:
        messages.success(request, f"{member.user.full_name} rejected.")

    return redirect("web_member_approvals" if request.POST.get("from_approvals") == "1" else "web_members")


@member_management_required
def member_detail(request, member_id):
    """Display one member and their church, group, and contribution context."""

    member = get_object_or_404(member_queryset_for_user(request.user), id=member_id)

    targets = MemberAnnualTarget.objects.filter(member=member).select_related(
        "category", "financial_year"
    )

    posted_contributions = Contribution.objects.filter(
        member=member,
        status="POSTED",
    ).select_related("category", "contribution_week")

    total_contributed = (
        posted_contributions.aggregate(total=models.Sum("amount"))["total"] or 0
    )
    contribution_count = posted_contributions.count()
    target_summary = targets.aggregate(
        total=models.Sum("target_amount"),
        contributed=models.Sum("contributed_amount"),
        remaining=models.Sum("remaining_amount"),
    )
    contributions = posted_contributions.order_by("-contribution_date", "-created_at")[
        :20
    ]

    context = {
        "member": member,
        "targets": targets,
        "contributions": contributions,
        "contribution_count": contribution_count,
        "total_contributed": total_contributed,
        "target_summary": target_summary,
        "can_manage_account": can_manage_member_account(request.user, member.user),
        "can_manage_targets": request.user.is_superuser or bool(request.user.system_roles & FINANCE_MANAGEMENT_ROLES),
    }

    return render(request, "members/member_detail.html", context)


@member_management_required
def member_profile_picture(request, member_id):
    """Return an authorized member's private profile picture."""

    member = get_object_or_404(member_queryset_for_user(request.user), id=member_id)
    return profile_picture_response(member.user)


@member_management_required
def member_create(request):
    """Create the linked user and member records through the domain service."""

    if request.method == "POST":
        form = MemberCreateForm(
            request.POST,
            request.FILES,
            request_user=request.user,
        )

        if form.is_valid():
            member = form.save()
            create_audit_log(
                user=request.user,
                church=member.church,
                action="MEMBER_CREATED",
                description=f"Created member {member.user.full_name} with Bahasha number {member.bahasha_number}.",
                entity_type="Member",
                entity_id=member.id,
                request=request,
            )
            messages.success(request, "Member created successfully.")
            return redirect("web_members")
    else:
        form = MemberCreateForm(request_user=request.user)

    return render(request, "members/create.html", {"form": form})


@member_management_required
def member_edit(request, member_id):
    """Update a member and linked account while enforcing church ownership."""

    member = manageable_member_for_user(request.user, member_id)

    if request.method == "POST":
        form = MemberEditForm(
            request.POST,
            request.FILES,
            member=member,
            request_user=request.user,
        )

        if form.is_valid():
            member = form.save()
            create_audit_log(
                user=request.user,
                church=member.church,
                action="MEMBER_UPDATED",
                description=f"Updated member {member.user.full_name}.",
                entity_type="Member",
                entity_id=member.id,
                request=request,
            )
            messages.success(request, "Member updated successfully.")
            return redirect("web_member_detail", member_id=member.pk)
    else:
        form = MemberEditForm(member=member, request_user=request.user)

    return render(request, "members/edit.html", {"form": form, "member": member})
