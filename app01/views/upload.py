"""文件上传：普通管理员与馆长可使用。"""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from app01 import models
from app01.forms import LibraryFileForm
from app01.middleware.auth import require_permission
from app01.utils.pagination import Pagination


@require_permission('upload')
def upload_list(request):
    qs = models.LibraryFile.objects.select_related('uploader')
    if not request.user.is_superuser:
        # 管理员看自己上传 + 公共资料
        qs = qs.filter(Q(uploader=request.user) |
                       Q(category=models.LibraryFile.CATEGORY_CHOICES[0][0]))
    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(remark__icontains=q))

    pg = Pagination(qs, request, per_page=10)
    return render(request, 'upload_list.html', {'pg': pg, 'files': pg.page_queryset, 'q': q})


@require_permission('upload')
def upload_form(request):
    if request.method == 'POST':
        form = LibraryFileForm(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.uploader = request.user
            obj.size = obj.file.size   # 记录真实字节数，用于列表展示
            obj.save()
            messages.success(request, f'文件《{obj.title}》上传成功')
            return redirect('/upload/list/')
        messages.error(request, '上传失败，请检查文件与表单')
    else:
        form = LibraryFileForm()
    return render(request, 'upload_form.html', {'form': form})


@require_permission('upload')
def upload_delete(request, pk):
    obj = get_object_or_404(models.LibraryFile, pk=pk)
    if request.method == 'POST':
        if request.user.is_superuser or obj.uploader_id == request.user.id:
            obj.file.delete(save=False)
            obj.delete()
            messages.success(request, '资料已删除')
        else:
            messages.error(request, '只能删除自己上传的资料')
    return redirect('/upload/list/')
