from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import Ban, CustomUser, Round

PASSWORD = 'correct-horse-battery'


def bearer(token):
    return {'HTTP_AUTHORIZATION': f'Bearer {token}'}


class AuthTestCase(APITestCase):
    def setUp(self):
        cache.clear()

    def make_user(self, username='alice', balance=0, **extra):
        return CustomUser.objects.create_user(
            email=f'{username}@example.com', username=username, password=PASSWORD,
            balance=balance, **extra,
        )

    def token_for(self, user):
        return str(AccessToken.for_user(user))


class TokenRevocationTests(AuthTestCase):
    def login(self, username='alice'):
        response = self.client.post('/login/', {'username': username, 'password': PASSWORD}, format='json')
        return bearer(response.data['token'])

    def test_logout_all_revokes_every_token_of_that_user(self):
        user = self.make_user('alice')
        phone, laptop = self.login(), self.login()
        self.assertEqual(self.client.get('/get_user/', **phone).status_code, 200)
        self.assertEqual(self.client.post('/logout_all/', **laptop).status_code, 200)
        for headers in (phone, laptop):
            self.assertEqual(self.client.get('/get_user/', **headers).status_code, 401)
        user.refresh_from_db()
        self.assertEqual(user.token_version, 1)

    def test_signing_in_again_works_after_logout_all(self):
        self.make_user('alice')
        self.client.post('/logout_all/', **self.login())
        self.assertEqual(self.client.get('/get_user/', **self.login()).status_code, 200)

    def test_other_users_keep_their_tokens(self):
        self.make_user('alice')
        self.make_user('bob')
        bob = self.login('bob')
        self.client.post('/logout_all/', **self.login())
        self.assertEqual(self.client.get('/get_user/', **bob).status_code, 200)


class LoginThrottleTests(AuthTestCase):
    def attempt(self, username, password):
        return self.client.post('/login/', {'username': username, 'password': password}, format='json')

    def test_locks_an_account_after_too_many_failures(self):
        self.make_user('alice')
        for _ in range(5):
            self.assertEqual(self.attempt('alice', 'wrong').status_code, 401)
        # Even the right password is refused while locked out.
        response = self.attempt('alice', PASSWORD)
        self.assertEqual(response.status_code, 429)
        self.assertIn('message', response.data)

    def test_other_accounts_are_not_affected(self):
        self.make_user('alice')
        self.make_user('bob')
        for _ in range(5):
            self.attempt('alice', 'wrong')
        self.assertEqual(self.attempt('bob', PASSWORD).status_code, 200)

    def test_a_successful_login_resets_the_count(self):
        self.make_user('alice')
        for _ in range(4):
            self.attempt('alice', 'wrong')
        self.assertEqual(self.attempt('alice', PASSWORD).status_code, 200)
        for _ in range(4):
            self.attempt('alice', 'wrong')
        self.assertEqual(self.attempt('alice', PASSWORD).status_code, 200)

    def test_unknown_usernames_are_counted_too(self):
        for _ in range(5):
            self.attempt('ghost', 'wrong')
        self.assertEqual(self.attempt('ghost', 'wrong').status_code, 429)


class RegisterLoginTests(AuthTestCase):
    def test_register_returns_a_working_token_and_starting_balance(self):
        response = self.client.post('/register/', {
            'email': 'new@example.com', 'username': 'newbie', 'password': PASSWORD,
        })
        self.assertEqual(response.status_code, 201)
        me = self.client.get('/get_user/', **bearer(response.data['token']))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data['username'], 'newbie')
        self.assertEqual(me.data['balance'], 10.5)

    def test_register_rejects_duplicates_and_weak_passwords(self):
        self.make_user('alice')
        duplicate = self.client.post('/register/', {
            'email': 'other@example.com', 'username': 'alice', 'password': PASSWORD,
        })
        self.assertEqual(duplicate.status_code, 400)
        weak = self.client.post('/register/', {
            'email': 'weak@example.com', 'username': 'weak', 'password': '12345678',
        })
        self.assertEqual(weak.status_code, 400)
        self.assertIn('message', weak.data)

    def test_login_issues_a_token_for_that_user(self):
        user = self.make_user('alice')
        response = self.client.post('/login/', {'username': 'alice', 'password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AccessToken(response.data['token'])['user_id'], str(user.pk))

    def test_login_does_not_reveal_whether_the_user_exists(self):
        self.make_user('alice')
        wrong_password = self.client.post('/login/', {'username': 'alice', 'password': 'nope-nope-nope'})
        unknown_user = self.client.post('/login/', {'username': 'ghost', 'password': PASSWORD})
        self.assertEqual(wrong_password.status_code, 401)
        self.assertEqual(unknown_user.status_code, 401)
        self.assertEqual(wrong_password.data, unknown_user.data)

    def test_system_accounts_cannot_log_in(self):
        CustomUser.objects.create_system(email='sys@example.com', username='sys', password=PASSWORD)
        response = self.client.post('/login/', {'username': 'sys', 'password': PASSWORD})
        self.assertEqual(response.status_code, 401)


class TokenTests(AuthTestCase):
    def test_requests_without_a_valid_token_are_rejected(self):
        self.assertEqual(self.client.get('/get_user/').status_code, 401)
        self.assertEqual(self.client.get('/get_user/', **bearer('garbage')).status_code, 401)

    def test_expired_token_is_rejected(self):
        token = AccessToken.for_user(self.make_user('alice'))
        token.set_exp(lifetime=-timedelta(seconds=1))
        self.assertEqual(self.client.get('/get_user/', **bearer(str(token))).status_code, 401)

    def test_a_token_is_not_looked_up_in_the_database(self):
        # Previously any string stored in the user's `token` column worked.
        self.assertFalse(hasattr(CustomUser, 'token'))


class UserEndpointTests(AuthTestCase):
    def test_timestamps_are_unix_seconds(self):
        user = self.make_user('alice')
        response = self.client.get('/get_user/', **bearer(self.token_for(user)))
        self.assertAlmostEqual(response.data['created_at'], user.created_at.timestamp(), places=3)

    def test_update_user_returns_the_full_user(self):
        user = self.make_user('alice')
        response = self.client.put(
            '/update_user/', {'username': 'alicia', 'email': 'alicia@example.com'},
            format='json', **bearer(self.token_for(user)),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['new_info']['username'], 'alicia')
        self.assertIn('created_at', response.data['new_info'])

    def test_update_user_cannot_take_another_users_name(self):
        self.make_user('bob')
        user = self.make_user('alice')
        response = self.client.put(
            '/update_user/', {'username': 'bob', 'email': 'alice@example.com'},
            format='json', **bearer(self.token_for(user)),
        )
        self.assertEqual(response.status_code, 400)

    def test_only_admins_can_look_up_or_change_other_users(self):
        player = self.make_user('alice')
        admin = self.make_user('boss', admin=True)
        self.make_user('bob', balance=5)

        denied = self.client.get('/get_user/bob', **bearer(self.token_for(player)))
        self.assertEqual(denied.status_code, 403)
        allowed = self.client.get('/get_user/bob', **bearer(self.token_for(admin)))
        self.assertEqual(allowed.status_code, 200)

        body = {'username': 'bob', 'balance': 50}
        self.assertEqual(
            self.client.post('/manage_balance/', body, format='json', **bearer(self.token_for(player))).status_code,
            403,
        )
        response = self.client.post('/manage_balance/', body, format='json', **bearer(self.token_for(admin)))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(CustomUser.objects.get(username='bob').balance, 50)


class SystemBalanceTests(AuthTestCase):
    def setUp(self):
        self.player = self.make_user('alice', balance=20)
        self.player_auth = bearer(self.token_for(self.player))
        out = StringIO()
        call_command('create_system_token', stdout=out)
        self.system_token = out.getvalue().strip()

    def post(self, path, money, system=True, auth=True):
        headers = dict(self.player_auth) if auth else {}
        if system:
            headers['HTTP_X_SYSTEM_TOKEN'] = self.system_token
        return self.client.post(path, {'MONEY': money}, format='json', **headers)

    def balance(self):
        return CustomUser.objects.get(pk=self.player.pk).balance

    def test_remove_and_add_balance(self):
        self.assertEqual(self.post('/remove_balance_system/', 5).status_code, 200)
        self.assertEqual(self.balance(), 15)
        self.assertEqual(self.post('/add_balance_system/', 12.5).status_code, 200)
        self.assertEqual(self.balance(), 27.5)

    def test_money_is_exact(self):
        # Ten additions of 0.1 would drift with floats.
        for _ in range(10):
            self.post('/add_balance_system/', 0.1)
        self.assertEqual(self.balance(), Decimal('21.00'))

    def test_amounts_with_more_than_two_decimals_are_rejected(self):
        self.assertEqual(self.post('/add_balance_system/', 1.005).status_code, 400)
        self.assertEqual(self.balance(), 20)

    def test_cannot_overdraw(self):
        self.assertEqual(self.post('/remove_balance_system/', 25).status_code, 400)
        self.assertEqual(self.balance(), 20)

    def test_negative_amounts_cannot_be_used_to_mint_coins(self):
        self.assertEqual(self.post('/remove_balance_system/', -100).status_code, 400)
        self.assertEqual(self.post('/add_balance_system/', -100).status_code, 400)
        self.assertEqual(self.balance(), 20)

    def test_a_player_cannot_call_the_system_endpoints_directly(self):
        self.assertEqual(self.post('/add_balance_system/', 1000, system=False).status_code, 403)
        self.assertEqual(self.balance(), 20)

    def test_a_player_token_is_not_a_system_token(self):
        response = self.client.post(
            '/add_balance_system/', {'MONEY': 1000}, format='json',
            HTTP_X_SYSTEM_TOKEN=self.token_for(self.player), **self.player_auth,
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.balance(), 20)

    def test_errors_use_the_message_format(self):
        response = self.post('/add_balance_system/', 1, system=False)
        self.assertEqual(response.data, {'message': 'A valid system token is required'})
        unauthenticated = self.client.get('/get_user/')
        self.assertIn('message', unauthenticated.data)

    def test_the_player_must_be_authenticated_too(self):
        self.assertEqual(self.post('/add_balance_system/', 1, auth=False).status_code, 401)


class BanTests(AuthTestCase):
    def setUp(self):
        self.admin = self.make_user('boss', admin=True)
        self.admin_auth = bearer(self.token_for(self.admin))
        self.player = self.make_user('alice', balance=20)
        self.player_auth = bearer(self.token_for(self.player))

    def ban(self, username='alice', **extra):
        body = {'username': username, 'reason': 'cheating', **extra}
        return self.client.post('/bans/', body, format='json', **self.admin_auth)

    def test_only_admins_can_manage_bans(self):
        body = {'username': 'boss', 'reason': 'nope'}
        self.assertEqual(self.client.post('/bans/', body, format='json', **self.player_auth).status_code, 403)
        self.assertEqual(self.client.get('/bans/', **self.player_auth).status_code, 403)

    def test_a_banned_player_cannot_log_in(self):
        self.assertEqual(self.ban().status_code, 201)
        response = self.client.post('/login/', {'username': 'alice', 'password': PASSWORD})
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.data['banned'])
        self.assertIn('cheating', response.data['message'])

    def test_a_wrong_password_does_not_reveal_a_ban(self):
        self.ban()
        response = self.client.post('/login/', {'username': 'alice', 'password': 'wrong-wrong'})
        self.assertEqual(response.status_code, 401)

    def test_an_existing_session_stops_working_immediately(self):
        self.assertEqual(self.client.get('/get_user/', **self.player_auth).status_code, 200)
        self.ban()
        response = self.client.get('/get_user/', **self.player_auth)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.data['banned'])
        self.assertEqual(response.data['ban']['reason'], 'cheating')

    def test_a_banned_player_cannot_be_debited_by_the_games_service(self):
        out = StringIO()
        call_command('create_system_token', stdout=out)
        self.ban()
        response = self.client.post(
            '/remove_balance_system/', {'MONEY': 5}, format='json',
            HTTP_X_SYSTEM_TOKEN=out.getvalue().strip(), **self.player_auth,
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(CustomUser.objects.get(pk=self.player.pk).balance, 20)

    def test_a_timed_ban_ends_by_itself(self):
        self.ban(duration_hours=1)
        self.assertEqual(self.client.get('/get_user/', **self.player_auth).status_code, 403)
        Ban.objects.update(expires=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.get('/get_user/', **self.player_auth).status_code, 200)

    def test_lifting_a_ban_restores_access_and_keeps_the_record(self):
        ban_id = self.ban().data['ban']['id']
        self.assertEqual(self.client.delete(f'/bans/{ban_id}/', **self.admin_auth).status_code, 200)
        self.assertEqual(self.client.get('/get_user/', **self.player_auth).status_code, 200)
        self.assertEqual(Ban.objects.count(), 1)
        self.assertEqual(Ban.objects.get().revoked_by, self.admin)
        # Lifting twice is an error: there is nothing active left.
        self.assertEqual(self.client.delete(f'/bans/{ban_id}/', **self.admin_auth).status_code, 404)

    def test_admins_and_yourself_cannot_be_banned(self):
        self.assertEqual(self.ban('boss').status_code, 400)
        other_admin = self.make_user('boss2', admin=True)
        self.assertEqual(self.ban(other_admin.username).status_code, 400)

    def test_banning_twice_is_rejected_and_unknown_users_404(self):
        self.assertEqual(self.ban().status_code, 201)
        self.assertEqual(self.ban().status_code, 400)
        self.assertEqual(self.ban('ghost').status_code, 404)

    def test_the_list_shows_only_active_bans_and_lookups_include_the_ban(self):
        self.make_user('bob')
        self.ban('alice')
        ban_id = self.ban('bob').data['ban']['id']
        self.client.delete(f'/bans/{ban_id}/', **self.admin_auth)

        listing = self.client.get('/bans/', **self.admin_auth)
        self.assertEqual([entry['username'] for entry in listing.data], ['alice'])

        lookup = self.client.get('/get_user/alice', **self.admin_auth)
        self.assertEqual(lookup.data['ban']['reason'], 'cheating')
        self.assertIsNone(self.client.get('/get_user/bob', **self.admin_auth).data['ban'])


class DashboardTests(AuthTestCase):
    def setUp(self):
        self.admin = self.make_user('boss', admin=True)
        self.admin_auth = bearer(self.token_for(self.admin))
        self.player = self.make_user('alice', balance=20)
        self.player_auth = bearer(self.token_for(self.player))
        out = StringIO()
        call_command('create_system_token', stdout=out)
        self.system_token = out.getvalue().strip()

    def record(self, game='roulette', bet=5, payout=0, result=7, auth=None, system=True):
        headers = dict(auth or self.player_auth)
        if system:
            headers['HTTP_X_SYSTEM_TOKEN'] = self.system_token
        return self.client.post(
            '/rounds/', {'game': game, 'bet': bet, 'payout': payout, 'result': result},
            format='json', **headers,
        )

    def test_only_the_games_service_can_record_rounds(self):
        self.assertEqual(self.record().status_code, 201)
        self.assertEqual(self.record(system=False).status_code, 403)
        self.assertEqual(Round.objects.count(), 1)

    def test_recorded_rounds_are_validated(self):
        self.assertEqual(self.record(game='poker').status_code, 400)
        self.assertEqual(self.record(bet=-1).status_code, 400)
        self.assertEqual(self.record(payout=-1).status_code, 400)

    def test_a_player_sees_their_own_rounds_newest_first(self):
        self.record(result=1)
        self.record(result=2, payout=10)
        rounds = self.client.get('/rounds/', **self.player_auth).data
        self.assertEqual([r['result'] for r in rounds], [2, 1])
        self.assertEqual([r['won'] for r in rounds], [True, False])

    def test_the_limit_is_respected_and_bounded(self):
        for result in range(5):
            self.record(result=result)
        self.assertEqual(len(self.client.get('/rounds/?limit=2', **self.player_auth).data), 2)
        self.assertEqual(len(self.client.get('/rounds/?limit=abc', **self.player_auth).data), 5)

    def test_players_cannot_read_other_players_data_but_admins_can(self):
        bob = self.make_user('bob')
        self.record(auth=bearer(self.token_for(bob)))
        self.assertEqual(self.client.get('/rounds/?username=bob', **self.player_auth).status_code, 403)
        self.assertEqual(self.client.get('/stats/?username=bob', **self.player_auth).status_code, 403)
        self.assertEqual(len(self.client.get('/rounds/?username=bob', **self.admin_auth).data), 1)
        self.assertEqual(self.client.get('/rounds/?username=ghost', **self.admin_auth).status_code, 404)

    def test_stats_add_up(self):
        self.record(bet=5, payout=0)
        self.record(bet=5, payout=10)
        self.record(bet=10, payout=0)
        stats = self.client.get('/stats/', **self.player_auth).data
        self.assertEqual(stats, {'rounds': 3, 'wins': 1, 'wagered': 20, 'paid_out': 10})

    def test_stats_for_a_player_with_no_rounds_are_zero(self):
        stats = self.client.get('/stats/', **self.player_auth).data
        self.assertEqual(stats, {'rounds': 0, 'wins': 0, 'wagered': 0, 'paid_out': 0})

    def test_the_user_list_is_admin_only_searchable_and_paginated(self):
        for name in ('bob', 'bobby', 'carol'):
            self.make_user(name)
        self.assertEqual(self.client.get('/users/', **self.player_auth).status_code, 403)

        found = self.client.get('/users/?search=bob', **self.admin_auth).data
        self.assertEqual(sorted(u['username'] for u in found['results']), ['bob', 'bobby'])
        self.assertEqual(found['count'], 2)

        page = self.client.get('/users/?page_size=2&page=2', **self.admin_auth).data
        self.assertEqual((page['page'], page['pages'], len(page['results'])), (2, 3, 2))

    def test_the_user_list_hides_system_accounts_and_shows_bans(self):
        self.client.post('/bans/', {'username': 'alice', 'reason': 'testing'}, format='json', **self.admin_auth)
        usernames = {u['username']: u for u in self.client.get('/users/', **self.admin_auth).data['results']}
        self.assertNotIn('system', usernames)
        self.assertEqual(usernames['alice']['ban']['reason'], 'testing')

    def test_the_overview_adds_up_and_is_admin_only(self):
        self.assertEqual(self.client.get('/overview/', **self.player_auth).status_code, 403)
        self.record(bet=5, payout=0)
        self.record(bet=10, payout=20)
        old = Round.objects.create(user=self.player, game='roulette', bet=100, payout=0, result=0)
        Round.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=2))
        self.client.post('/bans/', {'username': 'alice', 'reason': 'testing'}, format='json', **self.admin_auth)

        overview = self.client.get('/overview/', **self.admin_auth).data
        self.assertEqual(overview['users'], 2)
        self.assertEqual(overview['active_bans'], 1)
        self.assertEqual(overview['last_24h']['rounds'], 2)
        self.assertEqual(overview['last_24h']['house_profit'], -5)
        self.assertEqual(overview['total']['rounds'], 3)
        self.assertEqual(overview['total']['house_profit'], 95)
