"""模板标签：权限判断与状态徽章。

在 settings 中已注册为 builtins，模板里可直接使用。
"""
from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def has_perm(user, code):
    """{% if request.user|has_perm:'book_add' %}"""
    return user.has_permission(code)


@register.filter
def money(value):
    """金额千分位两位小数。"""
    try:
        return f'{float(value):,.2f}'
    except (TypeError, ValueError):
        return value or '0.00'


@register.filter
def cover_url(book):
    """封面地址；无封面返回空字符串（模板据此显示渐变占位块）。"""
    if book and book.cover:
        return book.cover.url
    return ''


@register.filter
def avatar_url(user):
    if user and user.avatar:
        return user.avatar.url
    return ''


@register.filter
def borrow_badge(record):
    """借阅状态徽章。"""
    mapping = {
        'borrowing': ('badge-info', '借阅中'),
        'overdue': ('badge-danger', '已逾期'),
        'returned': ('badge-muted', '已归还'),
    }
    css, label = mapping.get(record.display_status, ('badge-muted', '未知'))
    return mark_safe(f'<span class="badge {css}">{label}</span>')


@register.filter
def order_badge(order):
    mapping = {
        1: ('badge-warning', '待审批'),
        2: ('badge-info', '已审批'),
        3: ('badge-success', '已支付'),
        4: ('badge-danger', '已驳回'),
    }
    css, label = mapping.get(order.status, ('badge-muted', '未知'))
    return mark_safe(f'<span class="badge {css}">{label}</span>')


@register.filter
def task_badge(progress):
    mapping = {
        1: ('badge-info', '进行中'),
        2: ('badge-success', '已完成'),
        3: ('badge-muted', '已领取'),
    }
    css, label = mapping.get(progress.status, ('badge-muted', '未知'))
    return mark_safe(f'<span class="badge {css}">{label}</span>')


@register.filter
def category_label(category):
    return f'{category.code:02d} {category.short_name}'


@register.filter
def percent(part, total):
    try:
        if not total:
            return 0
        return round(float(part) * 100 / float(total), 1)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


@register.simple_tag
def query_string(request, **kwargs):
    """在保留现有查询参数的基础上替换指定参数，用于筛选联动。"""
    params = request.GET.copy()
    for k, v in kwargs.items():
        if v in (None, ''):
            params.pop(k, None)
        else:
            params[k] = v
    params.pop('page', None)
    return params.urlencode()
