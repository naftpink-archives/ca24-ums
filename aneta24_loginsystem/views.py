from django.http import JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView


class NotFoundApiView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, exception=None):
        return JsonResponse({'message': 'Not found'}, status=404)

    def post(self, request, exception=None):
        return JsonResponse({'message': 'Not found'}, status=404)

    def put(self, request, exception=None):
        return JsonResponse({'message': 'Not found'}, status=404)

    def patch(self, request, exception=None):
        return JsonResponse({'message': 'Not found'}, status=404)

    def delete(self, request, exception=None):
        return JsonResponse({'message': 'Not found'}, status=404)
