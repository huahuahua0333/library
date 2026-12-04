"""模板全局上下文：左侧导航需要的分区列表与用户信息。"""
from django.db.models import Count

from app01 import models


def site(request):
    """每个页面都能拿到分区树与当前用户的关键指标。"""
    if not getattr(request, 'user', None) or not request.user.is_authenticated:
        return {}

    categories = (models.Category.objects
                  .select_related('manager')
                  .annotate(book_count=Count('books'))
                  .order_by('code'))

    user = request.user
    return {
        'nav_categories': categories,
        'nav_borrow_count': user.current_borrow_count,
        'nav_is_manager': user.is_manager,
    }
