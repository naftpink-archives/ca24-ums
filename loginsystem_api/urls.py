from django.urls import path

from .views import LoginAPIView, RegisterAPIView, GetUserInfoApiView, RemoveBalanceSystemApiView, \
    GetOtherUserInfoApiView

urlpatterns = [
    path('login/', LoginAPIView.as_view(), name='login'),
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('get_info/', GetUserInfoApiView.as_view(), name='get_info'),
    path('get_user/', GetOtherUserInfoApiView.as_view(), name='get_user'),
    path('remove_balance_system/', RemoveBalanceSystemApiView.as_view(), name='remove_balance_system'),
]
