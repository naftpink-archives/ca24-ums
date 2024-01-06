from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser
from .serializers import LoginSerializer, RegisterSerializer, BalanceSerializer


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
            user = CustomUser.objects.get(username=serializer.validated_data['username'])
        except CustomUser.DoesNotExist:
            return Response({'message': 'User does not exist!'}, status=status.HTTP_404_NOT_FOUND)
        if user.system:
            return Response({'message': 'User does not exist!'}, status=status.HTTP_401_UNAUTHORIZED)
        if user.check_password(str(serializer.validated_data['password'])):
            return Response({'token': user.token}, status=status.HTTP_200_OK)
        else:
            return Response({'detail': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class GetUserInfoApiView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if request.headers.get('Authorization'):
            token = request.headers['Authorization']
            # print(request.headers)
            try:
                user = CustomUser.objects.filter(token=token).first()
                return Response({"id": user.id, "username": user.username, "email": user.email, "balance": user.balance,
                                 "admin": user.admin},
                                status=status.HTTP_200_OK)
            except AttributeError as e:
                # print(token)
                # print(e)
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)


class GetOtherUserInfoApiView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if request.headers.get('Authorization') and request.body.get('username'):
            token = request.headers['Authorization']
            username = request.body['username']
            # print(request.headers)
            try:
                user_admin = CustomUser.objects.filter(token=token).first()
                user = CustomUser.objects.filter(username=username).first()
                if user_admin.admin:
                    return Response({"id": user.id, "username": user.username, "email": user.email,
                                     "balance": user.balance, "admin": user.admin},
                                    status=status.HTTP_200_OK)
                else:
                    return Response({"message": "Insufficient permissions"}, status=status.HTTP_401_UNAUTHORIZED)
            except AttributeError as e:
                # print(token)
                # print(e)
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class RemoveBalanceSystemApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = BalanceSerializer(data=request.data)
        if request.headers.get('Authorization') and serializer.is_valid():
            token = request.headers['Authorization']
            systemtoken = serializer.validated_data['SYSTEM_TOKEN']
            sysuser = CustomUser.objects.filter(token=systemtoken).first()
            money = serializer.validated_data['MONEY']
            if sysuser is None:
                return Response({"message": "System token is not valid"}, status=status.HTTP_401_UNAUTHORIZED)
            if sysuser.system is False:
                return Response({"message": "Provided token does not belong to system"},
                                status=status.HTTP_401_UNAUTHORIZED)
            # print(request.headers)
            try:
                user = CustomUser.objects.filter(token=token).first()
                newbalance = user.balance - money
                if newbalance >= 0:
                    user.balance = newbalance
                    user.save()
                    return Response({"message": "Successfully removed balance"}, status=status.HTTP_200_OK)
                else:
                    return Response({"message": "User balance cannot be negative!"}, status=status.HTTP_400_BAD_REQUEST)
            except AttributeError as e:
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            print(request.headers["Authorization"])
            print(serializer.validated_data)
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)


class AddBalanceSystemApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = BalanceSerializer(data=request.data)
        if request.headers.get('Authorization') and serializer.is_valid():
            token = request.headers['Authorization']
            systemtoken = serializer.validated_data['SYSTEM_TOKEN']
            sysuser = CustomUser.objects.filter(token=systemtoken).first()
            money = serializer.validated_data['MONEY']
            if sysuser is None:
                return Response({"message": "System token is not valid"}, status=status.HTTP_401_UNAUTHORIZED)
            if sysuser.system is False:
                return Response({"message": "Provided token does not belong to system"},
                                status=status.HTTP_401_UNAUTHORIZED)
            # print(request.headers)
            try:
                user = CustomUser.objects.filter(token=token).first()
                if user.balance == 0:
                    return Response({"message": "You can't play without balance!"}, status=status.HTTP_400_BAD_REQUEST)
                newbalance = user.balance + money
                user.balance = newbalance
                user.save()
                return Response({"message": "Successfully added balance"}, status=status.HTTP_200_OK)
            except AttributeError as e:
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']

        if CustomUser.objects.filter(username=username).exists() or CustomUser.objects.filter(email=email).exists():
            return Response({'detail': 'User with this login or email already exists'},
                            status=status.HTTP_400_BAD_REQUEST)

        user = CustomUser.objects.create_user(email=email, username=username, password=password)
        user.set_password(password)
        user.save()

        refresh = RefreshToken.for_user(user)

        return Response({'detail': 'User created', 'token': str(refresh.access_token)},
                        status=status.HTTP_201_CREATED)


class HelloApiView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'message': 'hello!'}, status=status.HTTP_200_OK)
