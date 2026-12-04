"""借阅管理：办理借出、归还、续借与借阅记录。"""
from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app01 import models
from app01.forms import BorrowForm
from app01.middleware.auth import require_permission
from app01.utils import rbac
from app01.utils.pagination import Pagination

MAX_RENEW = 1  # 每册最多续借 1 次


@require_permission('borrow_list')
def borrow_list(request):
    """借阅记录列表（按权限限定范围）。"""
    qs = rbac.filter_borrows(
        request, models.BorrowRecord.objects.select_related(
            'reader', 'book', 'book__category', 'operator'))

    status = request.GET.get('status') or ''
    today = timezone.localdate()
    if status == 'borrowing':
        qs = qs.filter(status=models.BorrowRecord.STATUS_BORROWING, due_date__gte=today)
    elif status == 'overdue':
        qs = qs.filter(status=models.BorrowRecord.STATUS_BORROWING, due_date__lt=today)
    elif status == 'returned':
        qs = qs.filter(status=models.BorrowRecord.STATUS_RETURNED)

    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(reader__name__icontains=q) | Q(reader__username__icontains=q) |
                       Q(book__title__icontains=q))

    pg = Pagination(qs, request, per_page=10)
    stats = {
        'borrowing': qs.filter(status=models.BorrowRecord.STATUS_BORROWING,
                               due_date__gte=today).count(),
        'overdue': qs.filter(status=models.BorrowRecord.STATUS_BORROWING,
                             due_date__lt=today).count(),
        'returned': qs.filter(status=models.BorrowRecord.STATUS_RETURNED).count(),
    }
    return render(request, 'borrow_list.html', {
        'pg': pg, 'records': pg.page_queryset, 'status': status, 'q': q,
        'stats': stats, 'today': today,
    })


@require_permission('borrow_add')
def borrow_add(request):
    """办理借出：库存 -1，应还日期 = 借出日期 + 读者当前借期。"""
    books = rbac.filter_books(request, models.Book.objects.filter(
        available_copies__gt=0).select_related('category'))
    readers = models.User.objects.filter(is_active=True).order_by('username')

    if request.method == 'POST':
        form = BorrowForm(request.POST, readers=readers, books=books)
        if form.is_valid():
            record = form.save(commit=False)
            record.due_date = record.borrow_date + timedelta(days=record.reader.loan_days)
            record.operator = request.user
            with transaction.atomic():
                record.save()
                book = record.book
                book.available_copies -= 1
                book.save(update_fields=['available_copies'])
            messages.success(
                request,
                f'已为 {record.reader.display_name} 借出《{book.title}》，'
                f'应还日期 {record.due_date}')
            return redirect('/borrow/list/')
        messages.error(request, form.non_field_errors()[0]
                       if form.non_field_errors() else '借阅登记失败，请检查表单')
    else:
        form = BorrowForm(readers=readers, books=books,
                          initial={'borrow_date': timezone.localdate()})

    return render(request, 'borrow_form.html', {
        'form': form,
        'readers_meta': [{'id': r.id, 'name': r.display_name,
                          'left': r.borrowable_count, 'quota': r.quota_limit,
                          'days': r.loan_days} for r in readers],
        'books_meta': [{'id': b.id, 'title': b.title,
                        'stock': b.available_copies} for b in books],
    })


@require_permission('borrow_return')
def borrow_return(request, pk):
    """归还：写入归还日期与罚金，库存 +1。"""
    record = get_object_or_404(models.BorrowRecord, pk=pk)
    if record.status == models.BorrowRecord.STATUS_RETURNED:
        messages.error(request, '该记录已归还，请勿重复操作')
        return redirect('/borrow/list/')

    with transaction.atomic():
        record.return_date = timezone.localdate()
        record.fine = record.compute_fine()
        record.status = models.BorrowRecord.STATUS_RETURNED
        record.save()
        book = record.book
        book.available_copies = min(book.available_copies + 1, book.total_copies)
        book.save(update_fields=['available_copies'])

    tip = f'《{record.book.title}》已归还'
    if record.fine > 0:
        tip += f'，逾期 {record.overdue_days} 天，应收罚金 {record.fine} 元'
    messages.success(request, tip)
    return redirect('/borrow/list/')


@require_permission('borrow_my')
def borrow_renew(request, pk):
    """续借：未逾期、且未超过续借次数上限才可办理（读者也可自助续借）。"""
    record = get_object_or_404(models.BorrowRecord, pk=pk)
    if record.status == models.BorrowRecord.STATUS_RETURNED:
        messages.error(request, '该记录已归还，无需续借')
    elif record.overdue_days > 0:
        messages.error(request, '已逾期图书不能续借，请先归还并缴纳罚金')
    elif record.renew_count >= MAX_RENEW:
        messages.error(request, f'每册最多续借 {MAX_RENEW} 次')
    else:
        record.renew_count += 1
        record.due_date = record.due_date + timedelta(days=record.reader.loan_days)
        record.save(update_fields=['renew_count', 'due_date'])
        messages.success(request, f'续借成功，应还日期延至 {record.due_date}')
    return redirect('/borrow/list/')


@require_permission('borrow_my')
def my_borrows(request):
    """读者的「我的借阅」：在借 + 历史 + 额度信息。"""
    today = timezone.localdate()
    records = (request.user.borrows.select_related('book', 'book__category')
               .order_by('-id'))
    current = [r for r in records if r.status == models.BorrowRecord.STATUS_BORROWING]
    history = [r for r in records if r.status == models.BorrowRecord.STATUS_RETURNED]
    return render(request, 'my_borrows.html', {
        'current': current,
        'history': history[:12],
        'today': today,
        'fine_total': sum((r.compute_fine() for r in current), start=0) or 0,
        'max_renew': MAX_RENEW,
    })
