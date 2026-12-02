from django.urls import path

from .dashboard_views import (
    OverviewApiView,
    RoundListCreateApiView,
    StatsApiView,
    UserListApiView,
)
from .views import (
    AddBalanceSystemApiView,
    BanListCreateApiView,
    BanRevokeApiView,
    HelloApiView,
    LoginAPIView,
    LogoutAllApiView,
    ManageBalanceView,
    OtherUserInfoApiView,
    RegisterAPIView,
    RemoveBalanceSystemApiView,
    UpdateUserApiView,
    UserInfoApiView,
)

urlpatterns = [
    path('hello/', HelloApiView.as_view(), name='hello'),
    path('login/', LoginAPIView.as_view(), name='login'),
    path('logout_all/', LogoutAllApiView.as_view(), name='logout_all'),
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('get_user/', UserInfoApiView.as_view(), name='get_user'),
    path('get_user/<str:username>', OtherUserInfoApiView.as_view(), name='get_other_user'),
    path('update_user/', UpdateUserApiView.as_view(), name='update_user'),
    path('manage_balance/', ManageBalanceView.as_view(), name='manage_balance'),
    path('bans/', BanListCreateApiView.as_view(), name='bans'),
    path('bans/<int:ban_id>/', BanRevokeApiView.as_view(), name='ban_revoke'),
    path('rounds/', RoundListCreateApiView.as_view(), name='rounds'),
    path('stats/', StatsApiView.as_view(), name='stats'),
    path('users/', UserListApiView.as_view(), name='users'),
    path('overview/', OverviewApiView.as_view(), name='overview'),
    path('remove_balance_system/', RemoveBalanceSystemApiView.as_view(), name='remove_balance_system'),
    path('add_balance_system/', AddBalanceSystemApiView.as_view(), name='add_balance_system'),
]
