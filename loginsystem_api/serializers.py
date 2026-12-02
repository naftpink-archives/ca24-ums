from decimal import Decimal

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Ban, CustomUser, Round


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=2, max_length=10)
    password = serializers.CharField(write_only=True)


class RegisterSerializer(serializers.ModelSerializer):
    username = serializers.CharField(min_length=2, max_length=10)

    class Meta:
        model = CustomUser
        fields = ['email', 'username', 'password']
        extra_kwargs = {'password': {'write_only': True}}

    def validate_password(self, value):
        validate_password(value)
        return value


class UserSerializer(serializers.ModelSerializer):
    """Public view of a user. Timestamps are UNIX seconds, as the front-end expects."""
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = ['id', 'username', 'email', 'balance', 'admin', 'created_at', 'updated_at']
        read_only_fields = fields

    def get_created_at(self, user):
        return user.created_at.timestamp()

    def get_updated_at(self, user):
        return user.updated_at.timestamp()


class BanSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    banned_by = serializers.CharField(source='banned_by.username', read_only=True)
    created_at = serializers.SerializerMethodField()
    expires = serializers.SerializerMethodField()

    class Meta:
        model = Ban
        fields = ['id', 'username', 'reason', 'banned_by', 'created_at', 'expires']
        read_only_fields = fields

    def get_created_at(self, ban):
        return ban.created_at.timestamp()

    def get_expires(self, ban):
        return ban.expires.timestamp() if ban.expires else None


class AdminUserSerializer(UserSerializer):
    """What admins see about a user: the public fields plus any active ban."""
    ban = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ['ban']
        read_only_fields = fields

    def get_ban(self, user):
        ban = user.get_active_ban()
        return None if ban is None else BanSerializer(ban).data


class UpdateUserSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=2, max_length=10)
    email = serializers.EmailField()


class BalanceAdminSerializer(serializers.Serializer):
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    username = serializers.CharField(min_length=2, max_length=10)


class MoneySerializer(serializers.Serializer):
    # Strictly positive: a negative amount would reverse the operation.
    MONEY = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))


class RoundSerializer(serializers.ModelSerializer):
    created_at = serializers.SerializerMethodField()
    won = serializers.BooleanField(read_only=True)

    class Meta:
        model = Round
        fields = ['id', 'game', 'bet', 'payout', 'result', 'won', 'created_at']
        read_only_fields = fields

    def get_created_at(self, round_):
        return round_.created_at.timestamp()


class CreateRoundSerializer(serializers.Serializer):
    game = serializers.ChoiceField(choices=[game for game, _ in Round.GAMES])
    bet = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    payout = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    result = serializers.IntegerField()


class CreateBanSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=2, max_length=10)
    reason = serializers.CharField(min_length=3, max_length=200)
    # Hours until the ban ends; leave out for a permanent ban.
    duration_hours = serializers.IntegerField(min_value=1, max_value=24 * 365, required=False)
