"""首页概览与借阅数据统计。"""
from collections import OrderedDict
from datetime import timedelta

from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from app01 import models
from app01.middleware.auth import require_permission
from app01.utils import rbac


def home(request):
    return redirect('/index/')


@require_permission('index')
def index(request):
    """首页：关键指标 + 最新公告 + 热门图书 + 我的借阅。"""
    today = timezone.localdate()
    books = rbac.filter_books(request, models.Book.objects.all())
    borrows = rbac.filter_borrows(request, models.BorrowRecord.objects.all())

    stats = {
        'book_total': books.count(),
        'book_available': books.filter(available_copies__gt=0).count(),
        'copy_total': sum(books.values_list('total_copies', flat=True)) or 0,
        'reader_total': models.User.objects.filter(roles__code='reader').distinct().count()
                        if request.user.is_superuser else
                        models.User.objects.filter(city__isnull=False).count(),
        'borrowing': borrows.filter(status=models.BorrowRecord.STATUS_BORROWING).count(),
        'overdue': borrows.filter(status=models.BorrowRecord.STATUS_BORROWING,
                                  due_date__lt=today).count(),
        'returned_month': borrows.filter(
            status=models.BorrowRecord.STATUS_RETURNED,
            return_date__gte=today.replace(day=1)).count(),
    }

    # 热门图书：按累计借阅次数排序
    hot_books = (books.annotate(borrow_times=Count('borrows'))
                 .order_by('-borrow_times', '-id')[:5])

    announcements = (models.Announcement.objects
                     .select_related('publisher')
                     .filter(Q(scope=models.Announcement.SCOPE_ALL) |
                             Q(scope=models.Announcement.SCOPE_MANAGER,
                               publisher__roles__is_manager=True))
                     .distinct()[:4])

    my_borrows = []
    if request.user.is_reader:
        my_borrows = (request.user.borrows
                      .filter(status=models.BorrowRecord.STATUS_BORROWING)
                      .select_related('book', 'book__category')[:4])

    # 分区藏书量（首页迷你条形图）
    category_rows = (books.values('category__short_name')
                     .annotate(count=Count('id')).order_by('category__code')[:8])

    context = {
        'stats': stats,
        'hot_books': hot_books,
        'announcements': announcements,
        'my_borrows': my_borrows,
        'category_rows': category_rows,
        'today': today,
    }
    return render(request, 'index.html', context)


@require_permission('chart')
def chart(request):
    """数据统计大盘。"""
    return render(request, 'chart.html')


def _rows_to_dict(rows, key, value='count'):
    return [{key: r[key], value: r[value]} for r in rows]


@require_permission('chart')
def data_category(request):
    """各分区藏书量。"""
    rows = (rbac.filter_books(request, models.Book.objects.all())
            .values('category__short_name', 'category__code')
            .annotate(count=Count('id'))
            .order_by('category__code'))
    return JsonResponse({'status': True, 'data': [
        {'name': f'{r["category__code"]:02d} {r["category__short_name"]}',
         'count': r['count']} for r in rows]})


@require_permission('chart')
def data_monthly(request):
    """近 6 个月借出与归还趋势。"""
    today = timezone.localdate()
    months = []
    year, month = today.year, today.month
    for _ in range(6):
        months.append(f'{year}-{month:02d}')
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    months.reverse()

    borrows = rbac.filter_borrows(request, models.BorrowRecord.objects.all())
    data = []
    for m in months:
        data.append({
            'month': m,
            'borrow': borrows.filter(borrow_date__startswith=m).count(),
            'return': borrows.filter(return_date__startswith=m).count(),
        })
    return JsonResponse({'status': True, 'data': data})


@require_permission('chart')
def data_top_books(request):
    """借阅排行 Top 10。"""
    books = rbac.filter_books(request, models.Book.objects.all())
    rows = (books.annotate(times=Count('borrows'))
            .filter(times__gt=0).order_by('-times')[:10])
    return JsonResponse({'status': True, 'data': [
        {'name': b.title, 'count': b.times,
         'category': f'{b.category.code:02d} {b.category.short_name}'}
        for b in rows]})


@require_permission('chart')
def data_city(request):
    """读者地域分布（按城市）。"""
    rows = (models.User.objects.filter(city__isnull=False)
            .values('city__name').annotate(count=Count('id')).order_by('-count'))
    return JsonResponse({'status': True, 'data': [
        {'name': r['city__name'], 'count': r['count']} for r in rows]})


@require_permission('chart')
def data_status(request):
    """借阅状态构成：在借 / 逾期 / 已归还。"""
    today = timezone.localdate()
    borrows = rbac.filter_borrows(request, models.BorrowRecord.objects.all())
    borrowing = borrows.filter(status=models.BorrowRecord.STATUS_BORROWING)
    data = [
        {'name': '正常在借', 'count': borrowing.filter(due_date__gte=today).count()},
        {'name': '已逾期', 'count': borrowing.filter(due_date__lt=today).count()},
        {'name': '已归还', 'count': borrows.filter(
            status=models.BorrowRecord.STATUS_RETURNED).count()},
    ]
    return JsonResponse({'status': True, 'data': data})
