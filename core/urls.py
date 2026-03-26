from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing_view, name='landing'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('approve/<uidb64>/<token>/', views.approve_access_request, name='approve_access_request'),
    path('activate/<uidb64>/<token>/', views.activate_account, name='activate_account'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('access-requests/', views.access_requests, name='access_requests'),
    path('access-requests/<int:request_id>/<str:decision>/', views.review_access_request, name='review_access_request'),
    path('fleet/', views.fleet, name='fleet'),
    path('maintenance/', views.maintenance, name='maintenance'),
    path('health/', views.health, name='health'),
]
