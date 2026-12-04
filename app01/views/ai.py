"""AI 馆员助手：页面 + 问答接口。"""
import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from app01 import models
from app01.middleware.auth import require_permission
from app01.utils.ai import ask
from app01.utils import rbac

QUICK_QUESTIONS = [
    '现在有哪些书可以借？',
    '我可以借几本？能借多久？',
    '我借了哪些书，什么时候还？',
    '借阅逾期怎么处理？',
    '最近有什么借阅任务？',
    '02 分区有哪些可借图书？',
]


@require_permission('ai_assistant')
def assistant(request):
    """完整工作台页面。"""
    kind, value = rbac.get_scope_for_user(request.user)
    featured = (models.Book.objects.select_related('category')
                .filter(available_copies__gt=0))
    if kind == 'category':
        featured = featured.filter(category_id__in=value)
    featured = featured.order_by('-available_copies')[:6]

    return render(request, 'ai.html', {
        'quick_questions': QUICK_QUESTIONS,
        'featured': featured,
        'user_quota': request.user.quota_limit,
        'user_days': request.user.loan_days,
        'borrowing': request.user.current_borrow_count,
        'has_remote_ai': bool(settings.AI_API_KEY),
    })


@require_permission('ai_assistant')
@csrf_exempt
def ask_api(request):
    """问答接口：返回 {status, data, source}。"""
    if request.method != 'POST':
        return JsonResponse({'status': False, 'error': '请使用 POST 提交问题'})

    if request.content_type == 'application/json':
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except json.JSONDecodeError:
            return JsonResponse({'status': False, 'error': '请求格式不正确'})
        question = str(payload.get('question', '')).strip()
    else:
        question = (request.POST.get('question') or '').strip()

    if not question:
        return JsonResponse({'status': False, 'error': '问题不能为空'})
    if len(question) > 200:
        return JsonResponse({'status': False, 'error': '问题请控制在 200 字以内'})

    answer, source = ask(request.user, question)
    return JsonResponse({'status': True, 'data': answer, 'source': source})
