from django.urls import path

from .views import LoginAPIView, RegisterAPIView, GetUserInfoApiView, RemoveBalanceSystemApiView, \
    GetOtherUserInfoApiView, HelloApiView, AddBalanceSystemApiView, UpdateUserApiView

urlpatterns = [
    path('hello/', HelloApiView.as_view(), name='hello'),
    path('login/', LoginAPIView.as_view(), name='login'),
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('get_info/', GetUserInfoApiView.as_view(), name='get_info'),
    path('get_user/', GetOtherUserInfoApiView.as_view(), name='get_user'),
    path('update_user/', UpdateUserApiView.as_view(), name='update_user'),
    path('remove_balance_system/', RemoveBalanceSystemApiView.as_view(), name='remove_balance_system'),
    path('add_balance_system/', AddBalanceSystemApiView.as_view(), name='add_balance_system'),
]
