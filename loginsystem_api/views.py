from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import issue_token
from .exceptions import Banned
from .models import Ban, CustomUser
from .permissions import IsAdminOrSystem, IsSystemService
from .throttling import check_login_allowed, clear_login_failures, record_login_failure
from .serializers import (
    AdminUserSerializer,
    BalanceAdminSerializer,
    BanSerializer,
    CreateBanSerializer,
    LoginSerializer,
    MoneySerializer,
    RegisterSerializer,
    UpdateUserSerializer,
    UserSerializer,
)

STARTING_BALANCE = Decimal('10.50')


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
        check_login_allowed(request, data['username'])
        user = CustomUser.objects.filter(username=data['username'], system=False).first()
        # Same answer for "no such user" and "wrong password": do not reveal which.
        if user is None or not user.check_password(data['password']):
            record_login_failure(request, data['username'])
            return Response({'message': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
        clear_login_failures(request, data['username'])

        # Checked after the password so a stranger cannot probe who is banned.
        ban = user.get_active_ban()
        if ban is not None:
            raise Banned(ban)

        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])
        return Response({'token': str(issue_token(user))})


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
        return Response({'message': 'User created', 'token': str(issue_token(user))},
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
        return Response(AdminUserSerializer(user).data)


class LogoutAllApiView(APIView):
    """Revokes every token the user has, on every device, including this one."""

    def post(self, request):
        CustomUser.objects.filter(pk=request.user.pk).update(token_version=F('token_version') + 1)
        return Response({'message': 'Signed out everywhere'})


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


class BanListCreateApiView(APIView):
    """Admins list active bans and ban players."""
    permission_classes = [IsAdminOrSystem]
    parser_classes = [JSONParser]

    def get(self, request):
        bans = Ban.objects.active().select_related('user', 'banned_by').order_by('-created_at')
        return Response(BanSerializer(bans, many=True).data)

    def post(self, request):
        serializer = CreateBanSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(serializer)

        data = serializer.validated_data
        target = CustomUser.objects.filter(username=data['username']).first()
        if target is None:
            return Response({'message': "User doesn't exist"}, status=status.HTTP_404_NOT_FOUND)
        if target.pk == request.user.pk:
            return Response({'message': "You can't ban yourself"}, status=status.HTTP_400_BAD_REQUEST)
        if target.is_admin_or_system:
            return Response({'message': "Admins can't be banned"}, status=status.HTTP_400_BAD_REQUEST)
        if target.get_active_ban() is not None:
            return Response({'message': 'User is already banned'}, status=status.HTTP_400_BAD_REQUEST)

        hours = data.get('duration_hours')
        ban = Ban.objects.create(
            user=target,
            banned_by=request.user,
            reason=data['reason'],
            expires=timezone.now() + timedelta(hours=hours) if hours else None,
        )
        return Response({'message': 'User has been banned', 'ban': BanSerializer(ban).data},
                        status=status.HTTP_201_CREATED)


class BanRevokeApiView(APIView):
    """Lift a ban early. The record is kept for the history."""
    permission_classes = [IsAdminOrSystem]

    def delete(self, request, ban_id):
        ban = Ban.objects.active().filter(pk=ban_id).first()
        if ban is None:
            return Response({'message': 'No active ban with this id'}, status=status.HTTP_404_NOT_FOUND)
        ban.revoked_at = timezone.now()
        ban.revoked_by = request.user
        ban.save(update_fields=['revoked_at', 'revoked_by', 'updated_at'])
        return Response({'message': 'Ban lifted'})
