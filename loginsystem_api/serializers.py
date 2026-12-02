from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import CustomUser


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


class UpdateUserSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=2, max_length=10)
    email = serializers.EmailField()


class BalanceAdminSerializer(serializers.Serializer):
    balance = serializers.FloatField(min_value=0)
    username = serializers.CharField(min_length=2, max_length=10)


class MoneySerializer(serializers.Serializer):
    # Strictly positive: a negative amount would reverse the operation.
    MONEY = serializers.FloatField(min_value=0.01)
