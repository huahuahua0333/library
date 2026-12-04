"""用户管理与角色管理（角色管理仅管理人员可见）。"""
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app01 import models
from app01.forms import RoleForm, UserForm
from app01.middleware.auth import require_permission, require_manager
from app01.utils.pagination import Pagination


@require_permission('user_list')
def user_list(request):
    qs = models.User.objects.select_related('city').prefetch_related('roles')
    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(name__icontains=q) |
                       Q(phone__icontains=q))
    role = request.GET.get('role') or ''
    if role:
        qs = qs.filter(roles__code=role)
    active = request.GET.get('active') or ''
    if active in ('0', '1'):
        qs = qs.filter(is_active=active == '1')

    pg = Pagination(qs.distinct().order_by('id'), request, per_page=10)
    return render(request, 'user.html', {
        'pg': pg,
        'users': pg.page_queryset,
        'q': q,
        'role': role,
        'active': active,
        'roles': models.Role.objects.all(),
        'reader_count': models.User.objects.filter(roles__code='reader').distinct().count(),
        'manager_count': models.User.objects.filter(roles__is_manager=True).distinct().count(),
    })


@require_permission('user_add')
def user_add(request):
    if request.method == 'POST':
        form = UserForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'{user.display_name} 账号已创建')
            return redirect('/user/list/')
        messages.error(request, '创建失败，请检查表单提示')
    else:
        form = UserForm()
    return render(request, 'user_form.html', {'form': form, 'title': '新增用户'})


@require_permission('user_edit')
def user_edit(request, pk):
    obj = get_object_or_404(models.User, pk=pk)
    if request.method == 'POST':
        form = UserForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'{user.display_name} 信息已更新')
            return redirect('/user/list/')
        messages.error(request, '保存失败，请检查表单提示')
    else:
        form = UserForm(instance=obj)
    return render(request, 'user_form.html', {'form': form, 'title': '编辑用户',
                                              'object': obj})


@require_permission('user_edit')
def user_reset_pwd(request, pk):
    """重置密码：设为固定初始密码，便于演示与教学。"""
    obj = get_object_or_404(models.User, pk=pk)
    if request.method == 'POST':
        obj.set_password('123456')
        obj.save(update_fields=['password'])
        messages.success(request, f'{obj.display_name} 的密码已重置为 123456')
    return redirect('/user/list/')


@require_permission('user_del')
def user_del(request, pk):
    obj = get_object_or_404(models.User, pk=pk)
    if request.method == 'POST':
        if obj.id == request.user.id:
            messages.error(request, '不能删除当前登录账号')
        elif obj.is_superuser:
            messages.error(request, '馆长账号不允许删除')
        elif obj.borrows.filter(status=models.BorrowRecord.STATUS_BORROWING).exists():
            messages.error(request, '该用户还有未归还图书，不能删除')
        else:
            obj.delete()
            messages.success(request, '用户已删除')
    return redirect('/user/list/')


# ============================ 角色 ============================
@require_permission('role_list')
@require_manager
def role_list(request):
    """角色与权限一览：仅管理人员可查看。"""
    roles = (models.Role.objects.prefetch_related('permissions')
             .annotate(user_count=Count('users')))
    groups = []
    seen = set()
    for role in roles:
        for perm in role.permissions.all():
            if perm.group not in seen:
                seen.add(perm.group)
                groups.append(perm.group)

    return render(request, 'role.html', {'roles': roles, 'groups': groups})


@require_permission('role_edit')
def role_add(request):
    if request.method == 'POST':
        form = RoleForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '角色已创建')
            return redirect('/role/list/')
        messages.error(request, '创建失败，请检查表单')
    else:
        form = RoleForm()
    return render(request, 'role_form.html', {'form': form, 'title': '新增角色'})


@require_permission('role_edit')
def role_edit(request, pk):
    obj = get_object_or_404(models.Role, pk=pk)
    if request.method == 'POST':
        form = RoleForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, '角色已更新')
            return redirect('/role/list/')
        messages.error(request, '保存失败，请检查表单')
    else:
        form = RoleForm(instance=obj)
    return render(request, 'role_form.html', {'form': form, 'title': '编辑角色',
                                              'object': obj,
                                              'permissions': models.Permission.objects.all()})


@require_permission('role_edit')
def role_del(request, pk):
    obj = get_object_or_404(models.Role, pk=pk)
    if request.method == 'POST':
        if obj.users.exists():
            messages.error(request, '该角色下还有用户，不能删除')
        elif obj.code in ('super', 'librarian', 'reader'):
            messages.error(request, '内置角色不允许删除')
        else:
            obj.delete()
            messages.success(request, '角色已删除')
    return redirect('/role/list/')
