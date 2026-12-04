"""任务管理：发布借阅任务、查看进度、领取额度与借期奖励。"""
from datetime import timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app01 import models
from app01.forms import TaskForm
from app01.middleware.auth import require_permission


@require_permission('task_list')
def task_list(request):
    """任务中心：管理员看到发布按钮与全馆完成情况，读者看到自己的进度。"""
    tasks = models.ReadingTask.objects.select_related('publisher').order_by('-is_active',
                                                                           '-id')
    today = timezone.localdate()

    rows = []
    for t in tasks:
        progress = models.TaskProgress.objects.filter(task=t, reader=request.user).first()
        done_count = t.progress_of(request.user)
        rows.append({
            'task': t,
            'progress': progress,
            'done_count': done_count,
            'reach_target': done_count >= t.target_count,
            'percent': min(int(done_count * 100 / t.target_count), 100)
            if t.target_count else 0,
            'can_claim': (t.state == 'running' and done_count >= t.target_count
                          and (not progress or progress.status == models.TaskProgress.STATUS_DONE)),
            'remaining': max(t.target_count - done_count, 0),
        })

    admin_rows = []
    if request.user.is_manager:
        for t in tasks.filter(is_active=True):
            total = t.progresses.count()
            claimed = t.progresses.filter(status=models.TaskProgress.STATUS_CLAIMED).count()
            admin_rows.append({'task': t, 'total': total, 'claimed': claimed})

    return render(request, 'task.html', {
        'rows': rows, 'admin_rows': admin_rows, 'today': today,
    })


@require_permission('task_add')
def task_add(request):
    if request.method == 'POST':
        form = TaskForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.publisher = request.user
            obj.save()
            messages.success(request, '任务已发布')
            return redirect('/task/list/')
        messages.error(request, '发布失败，请检查表单')
    else:
        today = timezone.localdate()
        form = TaskForm(initial={'start_date': today, 'end_date': today + timedelta(days=30)})
    return render(request, 'task_form.html', {'form': form, 'title': '发布借阅任务'})


@require_permission('task_edit')
def task_edit(request, pk):
    obj = get_object_or_404(models.ReadingTask, pk=pk)
    if request.method == 'POST':
        form = TaskForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, '任务已更新')
            return redirect('/task/list/')
        messages.error(request, '保存失败，请检查表单')
    else:
        form = TaskForm(instance=obj)
    return render(request, 'task_form.html', {
        'form': form, 'title': '编辑任务', 'object': obj})


@require_permission('task_edit')
def task_del(request, pk):
    obj = get_object_or_404(models.ReadingTask, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, '任务已删除')
    return redirect('/task/list/')


@require_permission('task_list')
def task_claim(request, pk):
    """领取奖励：校验任务周期与完成数量，写入用户额度与借期。"""
    task = get_object_or_404(models.ReadingTask, pk=pk)
    if request.method != 'POST':
        return redirect('/task/list/')

    if task.state != 'running':
        messages.error(request, f'任务当前状态为「{task.state_text}」，无法领取')
        return redirect('/task/list/')

    done = task.progress_of(request.user)
    if done < task.target_count:
        messages.error(request, f'任务进度 {done}/{task.target_count}，还未完成')
        return redirect('/task/list/')

    progress = models.TaskProgress.objects.filter(task=task, reader=request.user).first()
    if progress and progress.status == models.TaskProgress.STATUS_CLAIMED:
        messages.info(request, '该任务奖励已经领取过了')
        return redirect('/task/list/')

    if not progress:
        progress = models.TaskProgress.objects.create(task=task, reader=request.user)

    progress.status = models.TaskProgress.STATUS_CLAIMED
    progress.completed_time = progress.completed_time or timezone.now()
    progress.claimed_time = timezone.now()
    progress.save(update_fields=['status', 'completed_time', 'claimed_time'])

    user = request.user
    user.quota_limit += task.reward_quota
    user.loan_days += task.reward_days
    user.save(update_fields=['quota_limit', 'loan_days'])

    messages.success(
        request,
        f'领取成功！可借册数 +{task.reward_quota}（现为 {user.quota_limit} 册），'
        f'借期 +{task.reward_days} 天（现为 {user.loan_days} 天）')
    return redirect('/task/list/')
