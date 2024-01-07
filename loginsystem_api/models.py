from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from rest_framework_simplejwt.tokens import RefreshToken


class CustomUserManager(BaseUserManager):
    def create_user(self, email, username, password=None, **extra_fields):
        if not email:
            raise ValueError('An e-mail field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, username, password, **extra_fields):
        extra_fields.setdefault('admin', True)
        if password is None:
            raise ValueError('A password must be set for the superuser')
        return self.create_user(email, username, password, **extra_fields)

    def create_system(self, email, username, password, **extra_fields):
        extra_fields.setdefault('admin', True)
        extra_fields.setdefault('system', True)
        if password is None:
            raise ValueError('A password must be set for the system')
        return self.create_user(email, username, password, **extra_fields)


class CustomUser(AbstractBaseUser, PermissionsMixin):
    id = models.AutoField(primary_key=True)
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=10, unique=True)
    token = models.TextField(blank=True, null=True)
    balance = models.FloatField(default=0)
    admin = models.BooleanField(default=False)
    system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_login = models.DateTimeField(null=True, blank=True)

    objects = CustomUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = str(RefreshToken.for_user(self).access_token)
        super().save()


class BanManager(models.Manager):
    def create_ban(self, user, banned_by, expires, reason):
        ban = self.model(user=user, banned_by=banned_by, expires=expires, reason=reason)
        ban.save(using=self._db)
        return ban


class Ban(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='banned_user')
    banned_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='banned_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=30)

    objects = BanManager()
