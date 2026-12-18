from django.db import transaction

from categories.services import create_default_categories
from web.access import ChurchWorkspaceMiddleware


@transaction.atomic
def create_church(form):
    """Create a church and its initial contribution categories together."""
    church = form.save()
    create_default_categories(church)
    return church


def set_workspace(request, church):
    """Persist an authorized workspace selection in the browser session."""
    key = ChurchWorkspaceMiddleware.session_key
    if church is None:
        request.session.pop(key, None)
    else:
        request.session[key] = church.pk
