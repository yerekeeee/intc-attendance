from django.contrib import admin
from import_export.admin import ImportExportModelAdmin
from .models import Course, Group, Student, Attendance
from .resources import UserResource, CourseResource, GroupResource, StudentResource, AttendanceResource
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

@admin.register(Course)
class CourseAdmin(ImportExportModelAdmin):
    resource_class = CourseResource
    list_display = ('id', 'name')
    search_fields = ('name',)

@admin.register(Group)
class GroupAdmin(ImportExportModelAdmin):
    resource_class = GroupResource
    list_display = ('id', 'name', 'course', 'curator')
    list_filter = ('course', 'curator')
    search_fields = ('name',)

@admin.register(Student)
class StudentAdmin(ImportExportModelAdmin):
    resource_class = StudentResource
    list_display = ('id', 'get_full_name', 'group')
    list_filter = ('group__course', 'group')
    search_fields = ('last_name', 'first_name')

@admin.register(Attendance)
class AttendanceAdmin(ImportExportModelAdmin):
    resource_class = AttendanceResource
    list_display = ('date', 'student', 'get_status_display', 'get_group')
    list_filter = ('date', 'status', 'student__group__course', 'student__group')
    search_fields = ('student__last_name', 'student__first_name')
    autocomplete_fields = ['student'] # Удобный поиск студента по имени

    @admin.display(description='Группа')
    def get_group(self, obj):
        return obj.student.group

class CustomUserAdmin(ImportExportModelAdmin, UserAdmin):
    """Расширяем стандартную админку пользователей, добавляя импорт/экспорт."""
    resource_class = UserResource
admin.site.unregister(User)
# Затем регистрируем нашу кастомную
admin.site.register(User, CustomUserAdmin)