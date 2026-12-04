"""数据范围（RBAC）。

馆长（超级管理员）看全馆数据；
分区管理员只看自己管理的分区；
读者只看与自己相关的记录。
"""
from app01 import models

ROLE_SUPER = 'super'
ROLE_LIBRARIAN = 'librarian'
ROLE_READER = 'reader'


def get_scope_for_user(user):
    """按用户计算数据范围，返回 (kind, value)。

    ('all', None)         全馆
    ('category', [ids])   指定分区（分区管理员）
    ('reader', user_id)   仅本人（读者）
    """
    if user.is_superuser:
        return ('all', None)
    codes = user.role_codes
    if ROLE_LIBRARIAN in codes:
        ids = list(user.managed_category_set.values_list('id', flat=True))
        # 没有绑定任何分区的管理员，退回全馆只读，避免页面空白
        return ('category', ids) if ids else ('all', None)
    return ('reader', user.id)


def get_scope(request):
    """基于请求的版本，便于视图层直接调用。"""
    return get_scope_for_user(request.user)


def filter_books(request, queryset):
    """按数据范围过滤图书。"""
    kind, value = get_scope(request)
    if kind == 'category':
        return queryset.filter(category_id__in=value)
    return queryset


def filter_borrows(request, queryset):
    """按数据范围过滤借阅记录。"""
    kind, value = get_scope(request)
    if kind == 'reader':
        return queryset.filter(reader_id=value)
    if kind == 'category':
        return queryset.filter(book__category_id__in=value)
    return queryset


def can_manage_category(request, category):
    """当前用户是否有权管理某个分区。"""
    user = request.user
    if user.is_superuser:
        return True
    return category.manager_id == user.id
