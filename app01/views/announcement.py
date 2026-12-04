"""公告系统。"""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app01 import models
from app01.forms import AnnouncementForm
from app01.middleware.auth import require_permission
from app01.utils.pagination import Pagination


def _visible_announcements(request):
    """读者看不到「仅管理人员」的公告。"""
    qs = models.Announcement.objects.select_related('publisher')
    if not request.user.is_manager:
        qs = qs.filter(scope=models.Announcement.SCOPE_ALL)
    return qs


@require_permission('announcement_list')
def announcement_list(request):
    qs = _visible_announcements(request)
    keyword = (request.GET.get('q') or '').strip()
    if keyword:
        qs = qs.filter(Q(title__icontains=keyword) | Q(content__icontains=keyword))

    pg = Pagination(qs, request, per_page=8)
    return render(request, 'announcement.html', {
        'pg': pg,
        'items': pg.page_queryset,
        'q': keyword,
        'today': timezone.localdate(),
    })


@require_permission('announcement_add')
def announcement_add(request):
    if request.method == 'POST':
        form = AnnouncementForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.publisher = request.user
            obj.save()
            messages.success(request, '公告已发布')
            return redirect('/announcement/list/')
        messages.error(request, '发布失败，请检查表单')
    else:
        form = AnnouncementForm()
    return render(request, 'announcement_form.html', {'form': form, 'title': '发布公告'})


@require_permission('announcement_edit')
def announcement_edit(request, pk):
    obj = get_object_or_404(models.Announcement, pk=pk)
    if request.method == 'POST':
        form = AnnouncementForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, '公告已更新')
            return redirect('/announcement/list/')
        messages.error(request, '保存失败，请检查表单')
    else:
        form = AnnouncementForm(instance=obj)
    return render(request, 'announcement_form.html', {
        'form': form, 'title': '编辑公告', 'object': obj})


@require_permission('announcement_top')
def announcement_toggle_top(request, pk):
    obj = get_object_or_404(models.Announcement, pk=pk)
    obj.is_top = not obj.is_top
    obj.save(update_fields=['is_top'])
    messages.success(request, '已置顶' if obj.is_top else '已取消置顶')
    return redirect('/announcement/list/')


@require_permission('announcement_del')
def announcement_del(request, pk):
    obj = get_object_or_404(models.Announcement, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, '公告已删除')
    return redirect('/announcement/list/')
