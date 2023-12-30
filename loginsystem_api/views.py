from django.shortcuts import render
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CustomUser
from .serializers import LoginSerializer


# Create your views here.
class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'message': 'Method not allowed!'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def delete(self, request):
        return Response({'message': 'Method not allowed!'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def post(self, request):
        print(request.data)
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        print(request.data)
        try:
            print(request.data)
            user = CustomUser.objects.get(login=serializer.validated_data['login'])
        except CustomUser.DoesNotExist:
            return Response({'message': 'User does not exist!'}, status=status.HTTP_404_NOT_FOUND)

        if user.check_password(str(serializer.validated_data['password'])):
            return Response({'token': user.token}, status=status.HTTP_200_OK)
        else:
            return Response({'detail': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
