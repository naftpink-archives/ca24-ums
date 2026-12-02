from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Report DRF's own errors as {'message': ...}, like every other response."""
    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and 'detail' in response.data:
        response.data = {'message': str(response.data['detail'])}
    return response
