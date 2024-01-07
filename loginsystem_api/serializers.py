from rest_framework import serializers

from .models import CustomUser, Ban


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=2, max_length=10)
    password = serializers.CharField(write_only=True)


class UpdateUserSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=10)
    email = serializers.EmailField()


class UpdateUserAdminSerializer(serializers.Serializer):
    email = serializers.EmailField()
    username = serializers.CharField(min_length=2, max_length=10)
    new_username = serializers.CharField(min_length=2, max_length=10)
    password = serializers.CharField(write_only=True)
    balance = serializers.FloatField()
    admin = serializers.BooleanField()


class BalanceSerializer(serializers.Serializer):
    MONEY = serializers.IntegerField()
    SYSTEM_TOKEN = serializers.CharField()


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['email', 'username', 'password']
        extra_kwargs = {'password': {'write_only': True}}


class BanSerializer(serializers.ModelSerializer):
    username = serializers.CharField(min_length=2, max_length=10)
    reason = serializers.CharField()
    expires = serializers.DateTimeField(required=False)
