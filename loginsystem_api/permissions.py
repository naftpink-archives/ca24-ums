from rest_framework.permissions import BasePermission
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from .models import CustomUser

SYSTEM_TOKEN_HEADER = 'X-System-Token'


class IsAdminOrSystem(BasePermission):
    message = "You don't have permissions!"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin_or_system)


class IsSystemService(BasePermission):
    """
    Requests made by a trusted service (the games service) on behalf of a
    player. The player authenticates with the normal Authorization header; the
    service proves itself with a system user's JWT in X-System-Token.
    """
    message = 'A valid system token is required'

    def has_permission(self, request, view):
        raw_token = request.headers.get(SYSTEM_TOKEN_HEADER)
        if not raw_token:
            return False
        try:
            user_id = AccessToken(raw_token)['user_id']
        except (TokenError, KeyError):
            return False
        return CustomUser.objects.filter(pk=user_id, system=True).exists()
