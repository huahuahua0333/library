"""图书管理（馆藏）与 22 个分区。"""
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app01 import models
from app01.forms import BookForm
from app01.middleware.auth import require_permission
from app01.utils import rbac
from app01.utils.pagination import Pagination


def _manageable_categories(request):
    """当前用户可维护的分区：馆长全部，分区管理员仅自己。"""
    qs = models.Category.objects.all()
    if request.user.is_superuser:
        return qs
    return qs.filter(manager=request.user)


@require_permission('book_list')
def book_list(request):
    """馆藏列表：关键词 + 分区 + 仅可借筛选。"""
    qs = rbac.filter_books(
        request, models.Book.objects.select_related('category').all())

    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(author__icontains=q) |
                       Q(isbn__icontains=q) | Q(publisher__icontains=q))
    category_id = request.GET.get('category') or ''
    if category_id.isdigit():
        qs = qs.filter(category_id=int(category_id))
    only_available = request.GET.get('only_available') == '1'
    if only_available:
        qs = qs.filter(available_copies__gt=0)

    pg = Pagination(qs, request, per_page=10)
    return render(request, 'book_list.html', {
        'pg': pg,
        'books': pg.page_queryset,
        'q': q,
        'category_id': category_id,
        'only_available': only_available,
        'categories': models.Category.objects.all(),
        'total': pg.total_count,
    })


@require_permission('book_list')
def book_detail(request, pk):
    """图书详情 + 借阅历史。"""
    book = get_object_or_404(
        models.Book.objects.select_related('category'), pk=pk)
    records = (book.borrows.select_related('reader')
               .order_by('-id')[:8]) if request.user.is_manager else []
    recent = book.borrows.values('borrow_date').annotate(
        count=Count('id')).order_by('-borrow_date')[:1]
    return render(request, 'book_detail.html', {
        'book': book, 'records': records, 'recent': recent,
        'today': timezone.localdate(),
        'can_edit': request.user.is_superuser or book.category.manager_id == request.user.id,
    })


@require_permission('book_add')
def book_add(request):
    """新增图书：分区管理员只能往自己分区入库。"""
    cats = _manageable_categories(request)
    if not cats.exists():
        messages.error(request, '你还没有被分配任何分区，暂时无法入库图书')
        return redirect('/category/list/')

    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, categories=cats)
        if form.is_valid():
            book = form.save(commit=False)
            # 新书入库：可借册数等于总册数
            book.available_copies = book.total_copies
            book.save()
            messages.success(request, f'《{book.title}》已入库，共 {book.total_copies} 册')
            return redirect('/book/list/')
        messages.error(request, '入库失败，请检查表单提示')
    else:
        form = BookForm(categories=cats)
    return render(request, 'book_form.html', {'form': form, 'title': '图书入库'})


@require_permission('book_edit')
def book_edit(request, pk):
    """编辑图书：改动总册数时按差值同步可借册数，保证库存一致。"""
    book = get_object_or_404(models.Book, pk=pk)
    cats = _manageable_categories(request)
    if not cats.filter(pk=book.category_id).exists():
        messages.error(request, '你无权维护该分区的图书')
        return redirect('/book/list/')

    old_total = book.total_copies
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, instance=book, categories=cats)
        if form.is_valid():
            obj = form.save(commit=False)
            delta = obj.total_copies - old_total
            new_available = obj.available_copies + delta
            # 已借出的册数不能被「改小总册数」覆盖，最低为 0
            obj.available_copies = max(min(new_available, obj.total_copies), 0)
            obj.save()
            messages.success(request, f'《{obj.title}》信息已更新')
            return redirect(f'/book/{obj.pk}/')
        messages.error(request, '保存失败，请检查表单提示')
    else:
        form = BookForm(instance=book, categories=cats)
    return render(request, 'book_form.html', {
        'form': form, 'title': '编辑图书', 'book': book})


@require_permission('book_del')
def book_del(request, pk):
    """删除图书：有未归还记录时禁止删除。"""
    book = get_object_or_404(models.Book, pk=pk)
    if not (request.user.is_superuser or book.category.manager_id == request.user.id):
        messages.error(request, '你无权删除该分区的图书')
        return redirect('/book/list/')
    if book.borrows.filter(status=models.BorrowRecord.STATUS_BORROWING).exists():
        messages.error(request, '该图书仍有未归还记录，不能删除')
        return redirect(f'/book/{pk}/')
    if request.method == 'POST':
        title = book.title
        book.delete()
        messages.success(request, f'《{title}》已下架')
    return redirect('/book/list/')


@require_permission('book_list')
def category_list(request):
    """22 个分区一览：藏书量、管理员、借阅情况。"""
    rows = (models.Category.objects.select_related('manager')
            .annotate(total=Count('books'),
                      available=Count('books', filter=Q(books__available_copies__gt=0)),
                      borrow_times=Count('books__borrows'))
            .order_by('code'))
    librarians = models.User.objects.filter(
        roles__code=rbac.ROLE_LIBRARIAN).distinct().order_by('username')
    return render(request, 'category_list.html', {
        'rows': rows,
        'librarians': librarians,
        'is_super': request.user.is_superuser,
        'can_assign': request.user.is_superuser,
    })


@require_permission('category_list')
def category_assign(request, pk):
    """馆长指派分区管理员。"""
    if not request.user.is_superuser:
        messages.error(request, '只有馆长可以调整分区管理员')
        return redirect('/category/list/')
    if request.method != 'POST':
        return redirect('/category/list/')

    category = get_object_or_404(models.Category, pk=pk)
    manager_id = request.POST.get('manager') or ''
    if manager_id.isdigit():
        manager = models.User.objects.filter(pk=int(manager_id)).first()
        if manager and rbac.ROLE_LIBRARIAN in manager.role_codes:
            category.manager = manager
            category.save(update_fields=['manager'])
            messages.success(request, f'{category.code:02d} {category.name} 管理员已设为 '
                                      f'{manager.display_name}')
        else:
            messages.error(request, '只能指派拥有「分区管理员」角色的用户')
    else:
        category.manager = None
        category.save(update_fields=['manager'])
        messages.success(request, f'{category.code:02d} 分区已取消管理员')
    return redirect('/category/list/')
