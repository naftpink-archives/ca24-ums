from rest_framework_simplejwt.authentication import JWTAuthentication

from .exceptions import Banned


class BanAwareJWTAuthentication(JWTAuthentication):
    """JWT authentication that refuses users while a ban is in force."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        ban = user.get_active_ban()
        if ban is not None:
            raise Banned(ban)
        return user, token
