import json

from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser, Ban
from .serializers import LoginSerializer, RegisterSerializer, BalanceSerializer, UpdateUserSerializer, \
    UpdateUserAdminSerializer, BanSerializer


# Create your views here.
class HelloApiView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'message': 'hello!'}, status=status.HTTP_200_OK)


class LoginAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = CustomUser.objects.get(username=serializer.validated_data['username'])
        except CustomUser.DoesNotExist:
            return Response({'message': 'User does not exist!'}, status=status.HTTP_404_NOT_FOUND)
        if user.system:
            return Response({'message': 'User does not exist!'}, status=status.HTTP_404_NOT_FOUND)
        if user.check_password(str(serializer.validated_data['password'])):
            user.last_login = timezone.now()
            user.save()
            return Response({'token': user.token}, status=status.HTTP_200_OK)
        else:
            return Response({'detail': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            username = serializer.validated_data['username']
            password = serializer.validated_data['password']

            if CustomUser.objects.filter(username=username).exists() or CustomUser.objects.filter(email=email).exists():
                return Response({'message': 'User with this login or email already exists'},
                                status=status.HTTP_400_BAD_REQUEST)

            user = CustomUser.objects.create_user(email=email, username=username, password=password)
            user.set_password(password)
            user.save()

            refresh = RefreshToken.for_user(user)

            return Response({'message': 'User created', 'token': str(refresh.access_token)},
                            status=status.HTTP_201_CREATED)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class GetUserInfoApiView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            user = CustomUser.objects.filter(token=token).first()
            return Response({"id": user.id, "username": user.username, "email": user.email, "balance": user.balance,
                             "admin": user.admin},
                            status=status.HTTP_200_OK)
        except AttributeError as e:
            return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)


class RemoveBalanceSystemApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = BalanceSerializer(data=request.data)
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        if serializer.is_valid():
            systemtoken = serializer.validated_data['SYSTEM_TOKEN']
            sysuser = CustomUser.objects.filter(token=systemtoken).first()
            money = serializer.validated_data['MONEY']
            if sysuser is None:
                return Response({"message": "System token is not valid"}, status=status.HTTP_401_UNAUTHORIZED)
            if sysuser.system is False:
                return Response({"message": "Provided token does not belong to system"},
                                status=status.HTTP_401_UNAUTHORIZED)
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
            return Response({"message": serializer.errors}, status=status.HTTP_401_UNAUTHORIZED)


class AddBalanceSystemApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = BalanceSerializer(data=request.data)
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        if serializer.is_valid():
            systemtoken = serializer.validated_data['SYSTEM_TOKEN']
            sysuser = CustomUser.objects.filter(token=systemtoken).first()
            money = serializer.validated_data['MONEY']
            if sysuser is None:
                return Response({"message": "System token is not valid"}, status=status.HTTP_401_UNAUTHORIZED)
            if sysuser.system is False:
                return Response({"message": "Provided token does not belong to system"},
                                status=status.HTTP_401_UNAUTHORIZED)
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
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class GetOtherUserInfoApiView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        if request.body.get('username'):
            token = request.headers['Authorization']
            username = request.body['username']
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
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class ChangePasswordApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def put(self, request):
        serializer = UpdateUserSerializer(data=request.data)
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        if serializer.is_valid():
            token = request.headers['Authorization']
            try:
                user = CustomUser.objects.filter(token=token).first()
                password = serializer.validated_data['password']
                if user.check_password(password) is False:
                    user.set_password(password)
                    refresh = RefreshToken.for_user(user)
                    user.token = str(refresh.access_token)
                user.save()
                return Response({'message': 'Password changed successfully', 'token': user.token},
                                status=status.HTTP_200_OK)
            except AttributeError as e:
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class UpdateUserApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def put(self, request):
        serializer = UpdateUserSerializer(data=request.data)
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        if serializer.is_valid():
            token = request.headers['Authorization']
            email = serializer.validated_data['email']
            username = serializer.validated_data['username']
            try:
                user = CustomUser.objects.filter(token=token).first()
                if user.username != username and CustomUser.objects.filter(
                        username=username).exists() or user.email != email and CustomUser.objects.filter(
                    email=email).exists():
                    return Response({'message': 'User with this login or email already exists'},
                                    status=status.HTTP_400_BAD_REQUEST)
                if user.username == username and user.email == email:
                    return Response({'message': 'Your details are the same!'}, status=status.HTTP_400_BAD_REQUEST)
                user.email = email
                user.username = username
                user.save()
                return Response({'message': 'User updated successfully',
                                 'new_info': {"id": user.id, "username": user.username, "email": user.email,
                                              "balance": user.balance,
                                              "admin": user.admin}},
                                status=status.HTTP_200_OK)
            except AttributeError as e:
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class UpdateUserAdminApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def put(self, request):
        serializer = UpdateUserAdminSerializer(data=request.data)
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        if serializer.is_valid():
            token = request.headers['Authorization']
            email = serializer.validated_data['email']
            username = serializer.validated_data['username']
            new_username = serializer.validated_data['new_username']
            balance = serializer.validated_data['balance']
            admin = serializer.validated_data['admin']
            try:
                user_admin = CustomUser.objects.filter(token=token).first()
                if user_admin.admin is False and user_admin.system is False:
                    return Response({"message": "You don't have permission!"}, status=status.HTTP_401_UNAUTHORIZED)
                user = CustomUser.objects.filter(username=username).first()
                if user.username != new_username and CustomUser.objects.filter(
                        username=new_username).exists() or user.email != email and CustomUser.objects.filter(
                    email=email).exists():
                    return Response({'message': 'User with this login or email already exists'},
                                    status=status.HTTP_400_BAD_REQUEST)
                user.email = email
                user.username = username
                user.balance = balance
                user.admin = admin
                user.save()
                return Response({'message': 'User updated successfully',
                                 'new_info': {"id": user.id, "username": user.username, "email": user.email,
                                              "balance": user.balance,
                                              "admin": user.admin}},
                                status=status.HTTP_200_OK)
            except AttributeError as e:
                return Response({"message": "Invalid token"}, status=status.HTTP_401_UNAUTHORIZED)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_401_UNAUTHORIZED)


class BanUserApiView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def get(self, request):
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        try:
            user = CustomUser.objects.filter(token=token).first()
            ban = Ban.objects.filter(user=user).first()
            banned_by = CustomUser.objects.filter(username=ban.banned_by).first()
            return Response({'banned_by': banned_by.username, 'reason': ban.reason, 'expires': ban.expires,
                             'created_at': ban.created_at, 'updated_at': ban.updated_at}, status=status.HTTP_200_OK)
        except CustomUser.DoesNotExist:
            return Response({"message": "User doesn't exist!"}, status=status.HTTP_404_NOT_FOUND)
        except Ban.DoesNotExist:
            return Response({"message": "User is not banned!"}, status=status.HTTP_404_NOT_FOUND)

    def post(self, request):
        token = request.headers.get('Authorization')
        if token is None:
            return Response({"message": "Token is not provided"}, status=status.HTTP_401_UNAUTHORIZED)
        serializer = BanSerializer(data=request.data)
        if serializer.is_valid():
            reason = serializer.validated_data.get('reason')
            username = serializer.validated_data.get('username')
            expires = serializer.validated_data.get('expires')
            try:
                admin_user = CustomUser.objects.get(token=token).first()
                if admin_user.admin is False and admin_user.system is False:
                    return Response({"message": "You don't have permissions to ban!"}, status=status.HTTP_404_NOT_FOUND)
                user = CustomUser.objects.get(username=username).first()
                Ban.objects.create_ban(admin=admin_user, user=user, reason=reason, expires=expires)
                return Response({"message": "User has been banned!"}, status=status.HTTP_200_OK)
            except CustomUser.DoesNotExist:
                return Response({"message": "User doesn't exist!"}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({"message": "Invalid data"}, status=status.HTTP_400_BAD_REQUEST)
