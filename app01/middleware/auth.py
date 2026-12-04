"""登录拦截与接口级权限校验。"""
from functools import wraps

from django.http import JsonResponse
from django.shortcuts import redirect

PUBLIC_PREFIXES = (
    '/login/',
    '/logout/',
    '/captcha/',
    '/static/',
    '/media/',
    '/admin/',
)


class AuthMiddleware:
    """未登录访问受保护页面时跳转登录页。"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if any(path.startswith(p) for p in PUBLIC_PREFIXES):
            return self.get_response(request)
        if not request.user.is_authenticated:
            return redirect('/login/?next=' + path)
        return self.get_response(request)


def require_permission(code):
    """权限装饰器：无权限跳 403 或返回 JSON。"""
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('/login/?next=' + request.path)
            if not request.user.has_permission(code):
                if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                    return JsonResponse({'status': False, 'error': '没有操作权限'},
                                        status=403)
                return redirect('/403/')
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


def require_manager(view_func):
    """仅管理人员（馆长 / 分区管理员）可访问。"""
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('/login/?next=' + request.path)
        if not request.user.is_manager:
            return redirect('/403/')
        return view_func(request, *args, **kwargs)
    return wrapped
