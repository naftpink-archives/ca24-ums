from django.http import JsonResponse


class TokenCheckMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def is_exempted_route(self, path):
        exempted_routes = ['/register', '/login', '/hello']
        return any(path.startswith(route) for route in exempted_routes)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not self.is_exempted_route(request.path):
            token = request.headers.get('Authorization')
            if token is None:
                return JsonResponse({'message': 'Token is missing'}, status=401)
        return None

    def __call__(self, request):
        request.token = request.headers.get("Authorization")
        response = self.get_response(request)
        return response
