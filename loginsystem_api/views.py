from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from .models import CustomUser
from .permissions import IsAdminOrSystem, IsSystemService
from .serializers import (
    BalanceAdminSerializer,
    LoginSerializer,
    MoneySerializer,
    RegisterSerializer,
    UpdateUserSerializer,
    UserSerializer,
)

STARTING_BALANCE = 10.5


def error_response(serializer, http_status=status.HTTP_400_BAD_REQUEST):
    """A {'message': ...} body with the first validation error as the message."""
    first_field, messages = next(iter(serializer.errors.items()))
    message = messages[0] if isinstance(messages, list) else str(messages)
    return Response({'message': str(message), 'errors': serializer.errors}, status=http_status)


class HelloApiView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'message': 'hello!'})


class LoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)

        data = serializer.validated_data
        user = CustomUser.objects.filter(username=data['username'], system=False).first()
        # Same answer for "no such user" and "wrong password": do not reveal which.
        if user is None or not user.check_password(data['password']):
            return Response({'message': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])
        return Response({'token': str(AccessToken.for_user(user))})


class RegisterAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)

        data = serializer.validated_data
        if CustomUser.objects.filter(username=data['username']).exists() \
                or CustomUser.objects.filter(email__iexact=data['email']).exists():
            return Response({'message': 'User with this login or email already exists'},
                            status=status.HTTP_400_BAD_REQUEST)

        user = CustomUser.objects.create_user(
            email=data['email'], username=data['username'],
            password=data['password'], balance=STARTING_BALANCE,
        )
        return Response({'message': 'User created', 'token': str(AccessToken.for_user(user))},
                        status=status.HTTP_201_CREATED)


class UserInfoApiView(APIView):
    """The signed-in user."""

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class OtherUserInfoApiView(APIView):
    permission_classes = [IsAdminOrSystem]

    def get(self, request, username):
        user = CustomUser.objects.filter(username=username).first()
        if user is None:
            return Response({'message': "User doesn't exist"}, status=status.HTTP_404_NOT_FOUND)
        return Response(UserSerializer(user).data)


class UpdateUserApiView(APIView):
    parser_classes = [JSONParser]

    def put(self, request):
        serializer = UpdateUserSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)

        user = request.user
        username = serializer.validated_data['username']
        email = serializer.validated_data['email']
        if user.username == username and user.email == email:
            return Response({'message': 'Your details are the same!'}, status=status.HTTP_400_BAD_REQUEST)
        taken = CustomUser.objects.exclude(pk=user.pk)
        if taken.filter(username=username).exists() or taken.filter(email__iexact=email).exists():
            return Response({'message': 'User with this login or email already exists'},
                            status=status.HTTP_400_BAD_REQUEST)

        user.username = username
        user.email = email
        user.save(update_fields=['username', 'email', 'updated_at'])
        return Response({'message': 'User updated successfully', 'new_info': UserSerializer(user).data})


class ManageBalanceView(APIView):
    """Admins set a user's balance."""
    permission_classes = [IsAdminOrSystem]
    parser_classes = [JSONParser]

    def post(self, request):
        serializer = BalanceAdminSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)

        target = CustomUser.objects.filter(username=serializer.validated_data['username']).first()
        if target is None:
            return Response({'message': "User doesn't exist"}, status=status.HTTP_404_NOT_FOUND)

        target.balance = serializer.validated_data['balance']
        target.save(update_fields=['balance', 'updated_at'])
        return Response({'message': 'Successfully updated balance', 'user': UserSerializer(target).data})


class SystemBalanceView(APIView):
    """
    Base for balance changes requested by the games service for the player
    identified by the Authorization header.
    """
    permission_classes = [IsAuthenticated, IsSystemService]
    parser_classes = [JSONParser]

    def apply(self, user, money):
        raise NotImplementedError

    def post(self, request):
        serializer = MoneySerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)

        # Lock the row so two concurrent bets cannot both spend the same coins.
        with transaction.atomic():
            user = CustomUser.objects.select_for_update().get(pk=request.user.pk)
            return self.apply(user, serializer.validated_data['MONEY'])


class RemoveBalanceSystemApiView(SystemBalanceView):
    def apply(self, user, money):
        if user.balance < money:
            return Response({'message': 'User balance cannot be negative!'}, status=status.HTTP_400_BAD_REQUEST)
        user.balance = F('balance') - money
        user.save(update_fields=['balance', 'updated_at'])
        return Response({'message': 'Successfully removed balance'})


class AddBalanceSystemApiView(SystemBalanceView):
    def apply(self, user, money):
        user.balance = F('balance') + money
        user.save(update_fields=['balance', 'updated_at'])
        return Response({'message': 'Successfully added balance'})
