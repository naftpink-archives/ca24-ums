from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken

from .exceptions import Banned


TOKEN_VERSION_CLAIM = 'ver'


def issue_token(user):
    """An access token that stops working once the user's token_version moves on."""
    token = AccessToken.for_user(user)
    token[TOKEN_VERSION_CLAIM] = user.token_version
    return token


class BanAwareJWTAuthentication(JWTAuthentication):
    """JWT authentication that refuses revoked tokens and banned users."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        if token.get(TOKEN_VERSION_CLAIM, 0) != user.token_version:
            raise AuthenticationFailed('Token has been revoked')
        ban = user.get_active_ban()
        if ban is not None:
            raise Banned(ban)
        return user, token
