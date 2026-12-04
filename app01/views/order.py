"""经费订单：采购、维修等经费申请与审批（馆长审批）。"""
from django.contrib import messages
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app01 import models
from app01.forms import OrderForm
from app01.middleware.auth import require_permission
from app01.utils.pagination import Pagination


def _gen_oid():
    """经费单号：JJ + 年月日 + 4 位流水。"""
    stamp = timezone.localdate().strftime('%Y%m%d')
    prefix = f'JJ{stamp}'
    last = (models.Order.objects.filter(oid__startswith=prefix)
            .order_by('-oid').values_list('oid', flat=True).first())
    seq = int(last[-4:]) + 1 if last else 1
    return f'{prefix}{seq:04d}'


@require_permission('order_list')
def order_list(request):
    """订单列表：馆长看全部，分区管理员看自己提交的。"""
    qs = models.Order.objects.select_related('applicant', 'approver')
    if not request.user.is_superuser:
        qs = qs.filter(applicant=request.user)

    status = request.GET.get('status') or ''
    if status.isdigit():
        qs = qs.filter(status=int(status))
    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(oid__icontains=q))

    total_amount = qs.filter(status__in=[models.Order.STATUS_APPROVED,
                                        models.Order.STATUS_PAID])
    stat = {
        'pending': qs.filter(status=models.Order.STATUS_PENDING).count(),
        'approved': qs.filter(status=models.Order.STATUS_APPROVED).count(),
        'paid_amount': total_amount.aggregate(s=Sum('amount'))['s'] or 0,
    }

    pg = Pagination(qs, request, per_page=10)
    return render(request, 'order_list.html', {
        'pg': pg, 'orders': pg.page_queryset, 'status': status, 'q': q,
        'stat': stat, 'is_super': request.user.is_superuser,
    })


@require_permission('order_add')
def order_add(request):
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.oid = _gen_oid()
            obj.applicant = request.user
            obj.save()
            messages.success(request, f'经费申请已提交，单号 {obj.oid}，等待馆长审批')
            return redirect('/order/list/')
        messages.error(request, '提交失败，请检查表单')
    else:
        form = OrderForm()
    return render(request, 'order_form.html', {'form': form})


@require_permission('order_approve')
def order_action(request, pk, action):
    """审批动作：approve / pay / reject，仅馆长可用。"""
    obj = get_object_or_404(models.Order, pk=pk)
    if request.method != 'POST':
        return redirect('/order/list/')

    if action == 'approve' and obj.status == models.Order.STATUS_PENDING:
        obj.status = models.Order.STATUS_APPROVED
        obj.approver = request.user
        messages.success(request, f'{obj.oid} 已审批通过')
    elif action == 'pay' and obj.status == models.Order.STATUS_APPROVED:
        obj.status = models.Order.STATUS_PAID
        obj.approver = obj.approver or request.user
        messages.success(request, f'{obj.oid} 已支付 {obj.amount} 元')
    elif action == 'reject' and obj.status == models.Order.STATUS_PENDING:
        obj.status = models.Order.STATUS_REJECTED
        obj.approver = request.user
        messages.success(request, f'{obj.oid} 已驳回')
    else:
        messages.error(request, '当前状态不允许该操作')
        return redirect('/order/list/')

    obj.save()
    return redirect('/order/list/')
