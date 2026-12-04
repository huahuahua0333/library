"""通用分页组件，输出与本项目 CSS 匹配的分页结构。"""
from django.utils.safestring import mark_safe


class Pagination:
    """对象列表分页。

    用法：pg = Pagination(queryset, request, per_page=10)
    pg.page_queryset / pg.total_count / pg.page_html()
    """

    def __init__(self, queryset, request, per_page=10, page_param='page'):
        self.request = request
        self.per_page = per_page
        self.page_param = page_param
        try:
            page = int(request.GET.get(page_param, '1'))
        except (TypeError, ValueError):
            page = 1

        self.total_count = queryset.count()
        self.total_page = max((self.total_count + per_page - 1) // per_page, 1)
        self.current_page = min(max(page, 1), self.total_page)

        self.start = (self.current_page - 1) * per_page
        self.page_queryset = queryset[self.start:self.start + per_page]

    def page_html(self):
        if self.total_page <= 1:
            return ''
        params = self.request.GET.copy()
        params.pop(self.page_param, None)
        qs = '&'.join(f'{k}={v}' for k, v in params.items())
        prefix = ('?' + qs + '&') if qs else '?'
        url = f'{self.request.path}{prefix}{self.page_param}='

        start = max(1, self.current_page - 2)
        end = min(self.total_page, self.current_page + 2)

        html = ['<nav class="pager">']
        html.append(
            f'<a class="pager-btn {"disabled" if self.current_page <= 1 else ""}" '
            f'href="{url}{max(self.current_page - 1, 1)}">上一页</a>'
        )
        if start > 1:
            html.append(f'<a class="pager-btn" href="{url}1">1</a>')
            if start > 2:
                html.append('<span class="pager-dots">…</span>')
        for i in range(start, end + 1):
            active = ' active' if i == self.current_page else ''
            html.append(f'<a class="pager-btn{active}" href="{url}{i}">{i}</a>')
        if end < self.total_page:
            if end < self.total_page - 1:
                html.append('<span class="pager-dots">…</span>')
            html.append(f'<a class="pager-btn" href="{url}{self.total_page}">'
                        f'{self.total_page}</a>')
        html.append(
            f'<a class="pager-btn {"disabled" if self.current_page >= self.total_page else ""}" '
            f'href="{url}{min(self.current_page + 1, self.total_page)}">下一页</a>'
        )
        html.append(f'<span class="pager-total">共 {self.total_count} 条</span>')
        html.append('</nav>')
        return mark_safe(''.join(html))
