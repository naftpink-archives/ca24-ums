from django.urls import path

from .views import LoginAPIView, RegisterAPIView, GetUserInfoApiView

urlpatterns = [
    path('login/', LoginAPIView.as_view(), name='login'),
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('get_info/', GetUserInfoApiView.as_view(), name='get_info'),
]
