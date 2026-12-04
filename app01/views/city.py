"""城市列表：展示读者来自哪里，并支持维护。"""
from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render

from app01 import models
from app01.forms import CityForm
from app01.middleware.auth import require_permission


@require_permission('city_list')
def city_list(request):
    rows = (models.City.objects.annotate(
        user_count=Count('users')).order_by('sort', 'id'))
    return render(request, 'city_list.html', {'rows': rows,
                                              'can_edit': request.user.has_permission('city_edit')})


@require_permission('city_edit')
def city_add(request):
    if request.method == 'POST':
        form = CityForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '城市已添加')
            return redirect('/city/list/')
        messages.error(request, '添加失败，请检查表单')
    else:
        form = CityForm()
    return render(request, 'city_form.html', {'form': form, 'title': '新增城市'})


@require_permission('city_edit')
def city_edit(request, pk):
    obj = get_object_or_404(models.City, pk=pk)
    if request.method == 'POST':
        form = CityForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, '城市已更新')
            return redirect('/city/list/')
        messages.error(request, '保存失败，请检查表单')
    else:
        form = CityForm(instance=obj)
    return render(request, 'city_form.html', {'form': form, 'title': '编辑城市'})


@require_permission('city_edit')
def city_del(request, pk):
    obj = get_object_or_404(models.City, pk=pk)
    if request.method == 'POST':
        if obj.users.exists():
            messages.error(request, '该城市下还有用户，不能删除')
        else:
            obj.delete()
            messages.success(request, '城市已删除')
    return redirect('/city/list/')
