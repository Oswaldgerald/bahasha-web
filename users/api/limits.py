"""Apply the shared attempt limits to the mobile API's error format."""

from api.common.errors import ApiError
from users.rate_limits import throttle_response

TOO_MANY_REQUESTS = 429


def enforce_limit(request, policy, identifier=""):
    """Reject a request once its client or account has used up the policy's budget."""
    limited = throttle_response(request, policy, identifier)
    if limited is None:
        return
    if limited.status_code == TOO_MANY_REQUESTS:
        raise ApiError("RATE_LIMITED", "Too many attempts. Please wait before trying again.", status=TOO_MANY_REQUESTS)
    raise ApiError("SERVICE_UNAVAILABLE", "This service is temporarily unavailable. Try again shortly.", status=503)
