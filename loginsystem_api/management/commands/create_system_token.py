from datetime import timedelta

from django.core.management.base import BaseCommand
from rest_framework_simplejwt.tokens import AccessToken

from loginsystem_api.models import CustomUser


class Command(BaseCommand):
    help = (
        'Create (if needed) a system user for a trusted service such as the games '
        'service and print a long-lived token for it. Use the output as SYSTEM_TOKEN.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--username', default='system')
        parser.add_argument('--days', type=int, default=365, help='token lifetime in days')

    def handle(self, *args, **options):
        username = options['username']
        user = CustomUser.objects.filter(username=username).first()
        if user is None:
            user = CustomUser.objects.create_system(email=f'{username}@system.invalid', username=username)
            user.set_unusable_password()
            user.save(update_fields=['password'])
        elif not user.system:
            self.stderr.write(f'User "{username}" exists and is not a system user.')
            return

        token = AccessToken.for_user(user)
        token.set_exp(lifetime=timedelta(days=options['days']))
        self.stdout.write(str(token))
