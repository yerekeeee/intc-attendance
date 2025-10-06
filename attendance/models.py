from django.db import models
from django.contrib.auth.models import User

class Course(models.Model):
    """Модель для учебных курсов (1, 2, 3, 4 курс)."""
    name = models.CharField(max_length=100, unique=True, verbose_name="Название курса")

    class Meta:
        verbose_name = "Курс"
        verbose_name_plural = "Курсы"
        ordering = ['name']

    def __str__(self):
        return self.name

class Group(models.Model):
    """Модель для учебных групп."""
    name = models.CharField(max_length=100, unique=True, verbose_name="Название группы")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='groups', verbose_name="Курс")
    curator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='curated_groups', verbose_name="Куратор")

    class Meta:
        verbose_name = "Группа"
        verbose_name_plural = "Группы"
        ordering = ['name']

    def __str__(self):
        return self.name

class Student(models.Model):
    """Модель студента. Не имеет связи с системным пользователем."""
    last_name = models.CharField(max_length=150, verbose_name="Фамилия")
    first_name = models.CharField(max_length=150, verbose_name="Имя")
    patronymic = models.CharField(max_length=150, blank=True, verbose_name="Отчество")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='students', verbose_name="Группа")

    class Meta:
        verbose_name = "Студент"
        verbose_name_plural = "Студенты"
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f"{self.last_name} {self.first_name}"

    def get_full_name(self):
        return f"{self.last_name} {self.first_name} {self.patronymic}".strip()
    get_full_name.short_description = "Полное имя"

class Attendance(models.Model):
    """Модель для учета посещаемости."""
    STATUS_CHOICES = [
        ('present', 'Присутствует'),
        ('absent', 'Отсутствует'),    # Было 'О', меняем на 'Н'
        ('sick', 'Болеет'),
        ('excused', 'Уважительная'),
        ('late', 'Опоздал'),
    ]
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendances', verbose_name="Студент")
    date = models.DateField(verbose_name="Дата")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, verbose_name="Статус")

    class Meta:
        verbose_name = "Запись о посещаемости"
        verbose_name_plural = "Посещаемость"
        # Гарантирует, что для одного студента в один день будет только одна запись
        unique_together = ('student', 'date')
        ordering = ['-date', 'student']

    def __str__(self):
        return f"{self.student} - {self.date} - {self.get_status_display()}"

    def get_status_short_display(self):
        """Возвращает короткое обозначение статуса для журнала."""
        status_map = {
            'present': 'П',
            'absent': 'Н',  # Изменено с 'О' на 'Н'
            'sick': 'Б',
            'excused': 'У',
            'late': 'О',
        }
        return status_map.get(self.status, '')