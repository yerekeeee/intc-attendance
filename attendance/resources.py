from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget
from .models import Course, Group, Student, Attendance
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
class CourseResource(resources.ModelResource):
    class Meta:
        model = Course
        fields = ('id', 'name',)
        import_id_fields = ('name',)
        skip_unchanged = True

# attendance/resources.py

# ... (остальные импорты и классы) ...

class GroupResource(resources.ModelResource):
    # Ищем курс по его названию
    course = fields.Field(
        column_name='course',
        attribute='course',
        widget=ForeignKeyWidget(Course, 'name')
    )
    # Ищем куратора по его логину (username).
    # Это поле теперь не обязательное для импорта.
    curator = fields.Field(
        column_name='curator_username', # В Excel файле колонка будет называться так
        attribute='curator',
        widget=ForeignKeyWidget(User, 'username')
    )

    class Meta:
        model = Group
        fields = ('id', 'name', 'course', 'curator')
        # Порядок колонок при экспорте
        export_order = ('id', 'name', 'course', 'curator_username')
        # При импорте ищем группу по имени, чтобы не создавать дубликаты
        import_id_fields = ('name',)
        skip_unchanged = True

class StudentResource(resources.ModelResource):
    group = fields.Field(column_name='group', attribute='group', widget=ForeignKeyWidget(Group, 'name'))

    class Meta:
        model = Student
        fields = ('id', 'last_name', 'first_name', 'patronymic', 'group')
        export_order = ('id', 'last_name', 'first_name', 'patronymic', 'group')
        skip_unchanged = True

class AttendanceResource(resources.ModelResource):
    student = fields.Field(column_name='student_fullname', attribute='student', widget=ForeignKeyWidget(Student, 'get_full_name'))
    group = fields.Field(column_name='group', attribute='student__group', widget=ForeignKeyWidget(Group, 'name'))
    date = fields.Field(column_name='date', attribute='date')
    status = fields.Field(column_name='status', attribute='get_status_display')

    class Meta:
        model = Attendance
        fields = ('id', 'date', 'student', 'group', 'status')
        export_order = ('id', 'date', 'student', 'group', 'status')


class UserResource(resources.ModelResource):
    class Meta:
        model = User
        fields = ('id', 'username', 'first_name', 'last_name', 'password')
        # Мы НЕ будем экспортировать хэш пароля
        export_order = ('id', 'username', 'first_name', 'last_name')
        import_id_fields = ('username',)
        skip_unchanged = True
        report_skipped = False

    def before_save_instance(self, instance, row, **kwargs):
        """
        Современная и правильная сигнатура метода.
        'row' - это словарь с данными из текущей строки импортируемого файла.
        """
        # Получаем пароль из импортируемой строки
        plain_password = row.get('password')

        # Если пароль в файле указан, хэшируем его
        if plain_password:
            instance.password = make_password(plain_password)

    def get_export_headers(self):
        """
        При экспорте мы хотим, чтобы колонка для пароля называлась 'password',
        даже если мы не будем ее заполнять. Это удобно для создания шаблона.
        """
        headers = super().get_export_headers()
        # Добавляем 'password' в конец заголовков, если его там нет
        if 'password' not in headers:
            headers.append('password')
        return headers