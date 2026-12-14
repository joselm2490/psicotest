from django.urls import path

from . import views

app_name = 'assessments'

urlpatterns = [
    path('', views.home, name='home'),
    path('proposito/', views.system_purpose_view, name='system_purpose'),
    path('informacion-cientifica/', views.scientific_info_view, name='scientific_info'),
    path('registro/', views.register_view, name='register'),
    path('registro/verificar/', views.verify_email_view, name='verify_email'),
    path('ingresar/', views.login_view, name='login'),
    path('recuperar/', views.password_reset_request_view, name='password_reset_request'),
    path('recuperar/verificar/', views.password_reset_verify_view, name='password_reset_verify'),
    path('recuperar/nueva-clave/', views.password_reset_confirm_view, name='password_reset_confirm'),
    path('salir/', views.logout_view, name='logout'),
    path('perfil/', views.profile_view, name='profile'),
    path('configuracion/', views.account_settings_view, name='account_settings'),
    path('empresa/', views.enterprise_dashboard, name='enterprise_dashboard'),
    path('panel-admin/', views.superuser_dashboard, name='superuser_dashboard'),
    path('panel-admin/resultados/', views.superuser_results, name='superuser_results'),
    path('panel-admin/usuarios/', views.superuser_users, name='superuser_users'),
    path('panel-admin/usuarios/<int:user_id>/estado/', views.superuser_toggle_user_active, name='superuser_toggle_user_active'),
    path('panel-admin/usuarios/<int:user_id>/eliminar/', views.superuser_delete_user, name='superuser_delete_user'),
    path('demo-resultado/', views.demo_result, name='demo_result'),
    path('test/<slug:slug>/', views.take_assessment, name='take_assessment'),
    path('invitacion/<uuid:token>/', views.invitation_entry_view, name='invitation_entry'),
    path('invitacion/<uuid:token>/evaluacion/', views.invitation_take_view, name='invitation_take'),
    path('resultado/<uuid:attempt_id>/', views.attempt_result, name='attempt_result'),
    path('resultado/<uuid:attempt_id>/pdf/', views.download_attempt_pdf, name='attempt_pdf'),
]
