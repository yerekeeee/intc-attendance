from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Главная страница и аутентификация
    path('', views.home, name='home'),
    path('login/', auth_views.LoginView.as_view(template_name='attendance/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),

    # URL для преподавателя
    path('dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('course/<int:course_id>/', views.select_group, name='select_group'),
    path('group/<int:group_id>/mark/', views.mark_attendance, name='mark_attendance'),
    path('group/<int:group_id>/report/', views.monthly_group_report, name='monthly_group_report'),

    # URL для администратора
    path('adminboard/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('adminboard/groups-list/', views.admin_groups_list, name='admin_groups_list'),  # <-- ДОБАВЬТЕ ЭТУ СТРОКУ

    # УБЕДИТЕСЬ, ЧТО ЭТА СТРОКА НА МЕСТЕ
    path('adminboard/group/<int:group_id>/bi/', views.group_bi_dashboard, name='group_bi_dashboard'),
    path('adminboard/courses/analytics/', views.course_analytics_dashboard, name='course_analytics_dashboard'),
    # <-- ДОБАВЬТЕ ЭТУ СТРОКУ
    path('adminboard/group/<int:group_id>/report/', views.monthly_group_report, name='admin_monthly_group_report'),

    path('adminboard/export/full-report/', views.export_full_report, name='export_full_report'),
]