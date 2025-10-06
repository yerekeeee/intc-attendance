from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from .models import Course, Group, Student, Attendance
from django.db.models import Count, Q
import datetime
from django.http import HttpResponse
from .resources import AttendanceResource
from django.db.models import Count, Q, Avg, Case, When, FloatField, F
from django.utils import timezone
from collections import defaultdict
import calendar


def is_admin(user):
    return user.is_staff

def home(request):
    return render(request, 'attendance/home.html')


@login_required
def teacher_dashboard(request):
    """
    Отображает главную панель для преподавателя.
    - Для куратора сразу отображается список его групп.
    - Для обычного преподавателя - список курсов для выбора.
    - Администратор перенаправляется на BI-панель.
    """
    if request.user.is_staff:
        return redirect('admin_dashboard')

    # Проверяем, курирует ли пользователь какие-либо группы
    curated_groups = Group.objects.filter(curator=request.user)

    if curated_groups.exists():
        # Если пользователь - куратор, передаем в шаблон только его группы
        context = {
            'curated_groups': curated_groups
        }
    else:
        # Если это обычный преподаватель, передаем все курсы
        courses = Course.objects.all()
        context = {
            'courses': courses
        }

    return render(request, 'attendance/teacher_dashboard.html', context)


@login_required
def select_group(request, course_id):
    course = get_object_or_404(Course, id=course_id)

    # Получаем все группы курса
    groups_in_course = course.groups.all()

    # Если пользователь - куратор, показываем ему только его группы в этом курсе
    if Group.objects.filter(curator=request.user).exists():
        groups_in_course = groups_in_course.filter(curator=request.user)
    return render(request, 'attendance/select_group.html', {'course': course, 'groups': groups_in_course})


@login_required
def mark_attendance(request, group_id):
    group = get_object_or_404(Group, id=group_id)
    students = group.students.all()
    today = datetime.date.today()

    if request.method == 'POST':
        for student in students:
            status = request.POST.get(f'status_{student.id}')
            if status:
                Attendance.objects.update_or_create(
                    student=student, date=today,
                    defaults={'status': status}
                )
        messages.success(request, f"Посещаемость для группы '{group.name}' успешно сохранена!")
        return redirect('select_group', course_id=group.course.id)

    existing_attendance = Attendance.objects.filter(student__group_id=group_id, date=today)
    attendance_map = {att.student_id: att.status for att in existing_attendance}

    context = {
        'group': group,
        'students': students,
        'today': today,
        'statuses': Attendance.STATUS_CHOICES,
        'attendance_map': attendance_map,
    }
    return render(request, 'attendance/mark_attendance.html', context)


# Убедитесь, что эта вспомогательная функция есть в файле
def is_admin(user):
    return user.is_staff


@login_required
@user_passes_test(is_admin, login_url='home')
def admin_dashboard(request):
    today = datetime.date.today()

    # --- 1. KPI карточки ---
    total_students = Student.objects.count()
    attendance_today = Attendance.objects.filter(date=today)
    present_today_count = attendance_today.filter(status='present').count()
    total_marked_today = attendance_today.count()
    total_groups = Group.objects.count()

    overall_percentage_today = (present_today_count * 100.0 / total_marked_today) if total_marked_today > 0 else 0

    # --- 2. Данные для круговой диаграммы (статусы за сегодня) ---
    status_distribution = attendance_today.values('status').annotate(count=Count('id')).order_by('status')
    pie_chart_labels = [dict(Attendance.STATUS_CHOICES).get(item['status']) for item in status_distribution]
    pie_chart_data = [item['count'] for item in status_distribution]

    # --- 3. Рейтинг групп ---
    group_stats = Group.objects.annotate(
        total_records=Count('students__attendances'),
        present_records=Count('students__attendances', filter=Q(students__attendances__status='present'))
    ).annotate(
        attendance_percentage=Case(
            When(total_records=0, then=0.0),
            default=(F('present_records') * 100.0 / F('total_records')),
            output_field=FloatField()
        )
    )
    active_groups = group_stats.order_by('-attendance_percentage')[:5]
    passive_groups = group_stats.order_by('attendance_percentage')[:5]

    # --- 4. Данные для графика динамики (15 дней) ---
    fifteen_days_ago = today - datetime.timedelta(days=14)
    daily_stats = Attendance.objects.filter(date__gte=fifteen_days_ago).values('date').annotate(
        total_marked=Count('id'),
        total_present=Count('id', filter=Q(status='present'))
    ).order_by('date')
    line_chart_data_map = {
        stat['date']: (stat['total_present'] * 100.0 / stat['total_marked']) if stat['total_marked'] > 0 else 0 for stat
        in daily_stats}

    line_chart_labels = []
    line_chart_data = []
    for i in range(15):
        day = fifteen_days_ago + datetime.timedelta(days=i)
        line_chart_labels.append(day.strftime('%d.%m'))
        line_chart_data.append(round(line_chart_data_map.get(day, 0), 1))

    # --- 5. Студенты с низкой посещаемостью ---
    low_attendance_students = Student.objects.annotate(
        absent_count=Count('attendances', filter=Q(attendances__status='absent'))
    ).filter(absent_count__gte=5).order_by('-absent_count')

    context = {
        'total_students': total_students,
        'present_today_count': present_today_count,
        'overall_percentage_today': overall_percentage_today,
        'active_groups': active_groups,
        'passive_groups': passive_groups,
        'total_groups': total_groups,
        'low_attendance_students': low_attendance_students,
        'pie_chart_labels': pie_chart_labels,
        'pie_chart_data': pie_chart_data,
        'line_chart_labels': line_chart_labels,
        'line_chart_data': line_chart_data,
    }
    return render(request, 'attendance/admin_dashboard.html', context)

login_required
@user_passes_test(is_admin, login_url='home')
def course_analytics_dashboard(request):
    """
    Собирает и отображает BI-аналитику для сравнения курсов.
    """
    # --- 1. Основной запрос для сбора статистики по каждому курсу ---
    course_analytics_data = Course.objects.annotate(
        total_records=Count('groups__students__attendances', distinct=True),
        present_records=Count('groups__students__attendances', filter=Q(groups__students__attendances__status='present'), distinct=True),
        absent_records=Count('groups__students__attendances', filter=Q(groups__students__attendances__status='absent'), distinct=True),
        sick_records=Count('groups__students__attendances', filter=Q(groups__students__attendances__status='sick'), distinct=True),
        student_count=Count('groups__students', distinct=True)
    ).annotate(
        attendance_percentage=Case(
            When(total_records=0, then=0.0),
            default=(F('present_records') * 100.0 / F('total_records')),
            output_field=FloatField()
        )
    ).order_by('-attendance_percentage')

    # --- 2. Данные для KPI-карточек ---
    best_course = course_analytics_data.first()
    worst_course = course_analytics_data.last()

    # --- 3. Подготовка данных для графика ---
    chart_labels = [course.name for course in course_analytics_data]
    chart_data = [round(course.attendance_percentage, 1) for course in course_analytics_data]

    context = {
        'course_analytics_data': course_analytics_data,
        'best_course': best_course,
        'worst_course': worst_course,
        'chart_labels': chart_labels,
        'chart_data': chart_data,
    }
    return render(request, 'attendance/course_analytics.html', context)


@login_required
@user_passes_test(is_admin, login_url='home')
def export_full_report(request):
    """
    Экспортирует полный отчет о посещаемости в формате XLSX.
    """
    attendance_resource = AttendanceResource()
    dataset = attendance_resource.export()

    response = HttpResponse(
        dataset.xlsx,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="full_attendance_report_{datetime.date.today()}.xlsx"'

    return response


@login_required
@user_passes_test(is_admin, login_url='home')
def group_bi_dashboard(request, group_id):
    """
    Собирает и отображает полную BI-аналитику для одной конкретной группы.
    """
    # --- 1. Начальная настройка ---
    group = get_object_or_404(Group, id=group_id)
    students_in_group = group.students.order_by('last_name', 'first_name')
    today = timezone.now().date()

    # --- 2. Расчет ключевых показателей (KPI) для карточек ---
    total_students_count = students_in_group.count()

    all_time_stats = Attendance.objects.filter(student__group=group).aggregate(
        total_records=Count('id'),
        present_records=Count('id', filter=Q(status='present')),
        absent_records=Count('id', filter=Q(status='absent'))
    )

    all_time_percentage = 0
    if all_time_stats.get('total_records', 0) > 0:
        all_time_percentage = (all_time_stats.get('present_records', 0) * 100.0) / all_time_stats['total_records']

    # --- 3. Подготовка данных для круговой диаграммы (все статусы за все время) ---
    status_distribution = Attendance.objects.filter(student__group=group) \
        .values('status') \
        .annotate(count=Count('id')) \
        .order_by('status')

    pie_chart_labels = [dict(Attendance.STATUS_CHOICES).get(item['status'], 'Неизвестно') for item in
                        status_distribution]
    pie_chart_data = [item['count'] for item in status_distribution]

    # --- 4. Подготовка данных для линейного графика (динамика за 30 дней) ---
    thirty_days_ago = today - datetime.timedelta(days=29)
    daily_stats = Attendance.objects.filter(student__group=group, date__gte=thirty_days_ago) \
        .values('date') \
        .annotate(
        total_marked=Count('id'),
        total_present=Count('id', filter=Q(status='present'))
    ).order_by('date')

    # Создаем карту с процентами для каждого дня, чтобы легко заполнить пропуски
    line_chart_data_map = {
        stat['date']: (stat['total_present'] * 100.0 / stat['total_marked']) if stat['total_marked'] > 0 else 0
        for stat in daily_stats
    }

    line_chart_labels_final = []
    line_chart_data_final = []
    for i in range(30):
        day = thirty_days_ago + datetime.timedelta(days=i)
        line_chart_labels_final.append(day.strftime('%d.%m'))
        line_chart_data_final.append(round(line_chart_data_map.get(day, 0), 1))

    # --- 5. Расчет списка студентов с наибольшим кол-вом пропусков ---
    top_absentees = students_in_group.annotate(
        absent_count=Count('attendances', filter=Q(attendances__status='absent'))
    ).filter(absent_count__gt=0).order_by('-absent_count')[:5]

    # --- 6. Получение статуса всех студентов группы на сегодня ---
    todays_attendance_qs = Attendance.objects.filter(student__group=group, date=today)
    todays_attendance_map = {att.student_id: (att.status, att.get_status_display()) for att in todays_attendance_qs}

    # --- 7. Сборка контекста для передачи в шаблон ---
    context = {
        'group': group,
        'today': today,

        # Данные для KPI
        'total_students': total_students_count,
        'all_time_percentage': all_time_percentage,
        'total_absences': all_time_stats.get('absent_records', 0),

        # Данные для графиков
        'pie_chart_labels': pie_chart_labels,
        'pie_chart_data': pie_chart_data,
        'line_chart_labels': line_chart_labels_final,
        'line_chart_data': line_chart_data_final,

        # Данные для списков
        'top_absentees': top_absentees,
        'students_in_group': students_in_group,
        'todays_attendance_map': todays_attendance_map,
    }

    return render(request, 'attendance/group_bi_dashboard.html', context)


@login_required
def monthly_group_report(request, group_id):
    """
    Отображает детальный ежемесячный отчет в виде таблицы-журнала.
    """
    group = get_object_or_404(Group, id=group_id)
    students_in_group = group.students.order_by('last_name', 'first_name')

    # 1. Определяем год и месяц
    current_date = timezone.now().date()
    try:
        year = int(request.GET.get('year', current_date.year))
        month = int(request.GET.get('month', current_date.month))
    except (ValueError, TypeError):
        year = current_date.year
        month = current_date.month

    # 2. Получаем дни месяца и все отметки одним запросом
    month_range = calendar.monthrange(year, month)
    days_in_month = range(1, month_range[1] + 1)

    attendances = Attendance.objects.filter(
        student__group=group,
        date__year=year,
        date__month=month
    )

    # 3. НОВАЯ СТРУКТУРА: Создаем сетку {student_id: {day: 'Статус'}}
    journal_data = {student.id: {day: '' for day in days_in_month} for student in students_in_group}
    for attendance in attendances:
        # Берем первую букву от статуса (Присутствует -> П)
        journal_data[attendance.student_id][attendance.date.day] = attendance.get_status_short_display()

    # 4. Навигация по месяцам
    selected_date = datetime.date(year, month, 1)
    prev_month = (selected_date - datetime.timedelta(days=1)).replace(day=1)
    next_month = (selected_date + datetime.timedelta(days=32)).replace(day=1)

    context = {
        'group': group,
        'students': students_in_group,
        'days': days_in_month,
        'journal_data': journal_data,  # Передаем новую сетку
        'selected_date': selected_date,
        'prev_month': prev_month,
        'next_month': next_month,
        'is_current_month': (year == current_date.year and month == current_date.month)
    }
    return render(request, 'attendance/monthly_group_report.html', context)


@login_required
@user_passes_test(is_admin, login_url='home')
def admin_groups_list(request):
    """
    Отображает страницу со списком всех групп для навигации по отчетам.
    """
    all_groups = Group.objects.select_related('course', 'curator').annotate(
        student_count=Count('students')
    ).order_by('course__name', 'name')

    context = {
        'all_groups': all_groups
    }
    return render(request, 'attendance/admin_groups_list.html', context)