from django.urls import path

from .views import LoginAPIView, RegisterAPIView, UserInfoApiView, RemoveBalanceSystemApiView, \
    OtherUserInfoApiView, HelloApiView, AddBalanceSystemApiView, UpdateUserApiView, UpdateUserAdminApiView, \
    ManageBalanceView

urlpatterns = [
    path('hello/', HelloApiView.as_view(), name='hello'),
    path('login/', LoginAPIView.as_view(), name='login'),
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('get_user/', UserInfoApiView.as_view(), name='get_user'),
    path('get_user/<str:username>', OtherUserInfoApiView.as_view(), name='get_other_user'),
    path('update_user/', UpdateUserApiView.as_view(), name='update_user'),
    path('manage_balance/', ManageBalanceView.as_view(), name='manage_balance'),
    # path('update_user_admin/', UpdateUserAdminApiView.as_view(), name='update_user_admin'),
    path('remove_balance_system/', RemoveBalanceSystemApiView.as_view(), name='remove_balance_system'),
    path('add_balance_system/', AddBalanceSystemApiView.as_view(), name='add_balance_system'),
]
