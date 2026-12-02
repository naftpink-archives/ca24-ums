from rest_framework import status
from rest_framework.exceptions import APIException


class Banned(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = 'banned'

    def __init__(self, ban):
        super().__init__(f'Your account is banned: {ban.reason}')
        self.ban = ban


def ban_payload(ban):
    return {
        'id': ban.id,
        'reason': ban.reason,
        'expires': ban.expires.timestamp() if ban.expires else None,
        'created_at': ban.created_at.timestamp(),
    }


def api_exception_handler(exc, context):
    """Report DRF's own errors as {'message': ...}, like every other response."""
    # Imported here: rest_framework.views loads the authentication classes,
    # which import this module.
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is None:
        return response
    if isinstance(exc, Banned):
        response.data = {'message': str(exc.detail), 'banned': True, 'ban': ban_payload(exc.ban)}
    elif isinstance(response.data, dict) and 'detail' in response.data:
        response.data = {'message': str(response.data['detail'])}
    return response
