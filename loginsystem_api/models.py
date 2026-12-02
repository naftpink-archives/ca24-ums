from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q
from django.utils import timezone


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

    def create_system(self, email, username, password=None, **extra_fields):
        """A service account (e.g. the games service). It cannot log in."""
        extra_fields.setdefault('admin', True)
        extra_fields.setdefault('system', True)
        return self.create_user(email, username, password, **extra_fields)


class CustomUser(AbstractBaseUser, PermissionsMixin):
    id = models.AutoField(primary_key=True)
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=10, unique=True)
    # Exact money: two decimal places, never floats.
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    # Bumped to sign the user out everywhere: older tokens stop working.
    token_version = models.PositiveIntegerField(default=0)
    admin = models.BooleanField(default=False)
    system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_login = models.DateTimeField(null=True, blank=True)

    objects = CustomUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    @property
    def is_admin_or_system(self):
        return self.admin or self.system

    def get_active_ban(self):
        """The ban currently in force for this user, if any."""
        return Ban.objects.active().filter(user=self).order_by('-created_at').first()


class BanQuerySet(models.QuerySet):
    def active(self):
        """Bans that have not been lifted and have not expired."""
        return self.filter(revoked_at__isnull=True).filter(
            Q(expires__isnull=True) | Q(expires__gt=timezone.now())
        )


class Ban(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='bans')
    banned_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='bans_issued')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # None means the ban never expires.
    expires = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=200)
    # Lifting a ban keeps the record for the history.
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='bans_revoked',
    )

    objects = BanQuerySet.as_manager()


class Round(models.Model):
    """One played round of a game. Recorded by the games service."""
    GAMES = [('roulette', 'Roulette'), ('hash_dice', 'Hash Dice')]

    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='rounds')
    game = models.CharField(max_length=20, choices=GAMES)
    bet = models.DecimalField(max_digits=12, decimal_places=2)
    # Total paid out, stake included. Zero on a loss.
    payout = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    # The number the wheel stopped on, or the die roll.
    result = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['user', '-created_at'])]

    @property
    def won(self):
        return self.payout > 0
