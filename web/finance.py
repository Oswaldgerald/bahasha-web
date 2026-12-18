from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from web.finance_api import setup_queryset


def finance_screen(request, kind, *, create=False, pk=None, generate=False):
    """Mount a finance directory, editor, or generation screen."""
    if pk is not None:
        get_object_or_404(setup_queryset(request.user, kind), pk=pk)
        read, write, args = "finance_edit_form", "finance_update", [kind, pk]
    elif generate:
        read, write, args = "finance_generate_form", "finance_generate", []
    elif create:
        read, write, args = "finance_create_form", "finance_create", [kind]
    else:
        read, write, args = "finance_directory", None, [kind]
    return render(request, "staff/finance.html", {
        "kind": kind, "generate": generate, "endpoint": reverse(f"web-api-v1:{read}", args=args),
        "submit": reverse(f"web-api-v1:{write}", args=args) if write else "",
    })
