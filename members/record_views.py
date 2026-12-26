"""Pages where signed-in members read the records kept about them."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from members.models import Member


def own_record_view(mode, endpoint):
    """Build a page showing one kind of the signed-in member's own records."""

    @never_cache
    @login_required(login_url="login")
    @require_GET
    def view(request):
        """Host the React screen for accounts linked to a member record."""
        get_object_or_404(Member, user=request.user)
        return render(request, "members/records.html", {
            "mode": mode, "endpoint": reverse(f"web-api-v1:{endpoint}"),
        })

    return view


my_membership = own_record_view("membership", "my_membership")
my_contributions = own_record_view("contributions", "my_contributions")
my_payments = own_record_view("payments", "my_payments")
my_messages = own_record_view("messages", "my_messages")
