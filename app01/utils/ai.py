"""AI 助手引擎。

两条路径：
1. 本地规则引擎：直接查数据库回答「哪些书能借、能借多久、我的借阅」等问题，
   不依赖网络，保证任何环境都能演示；
2. 大模型：配置了 AI_API_KEY 时，把馆藏摘要 + 规则知识库拼进提示词交给模型，
   回答更自然；调用失败自动回退到本地规则引擎。
"""
import json
import re
import urllib.error
import urllib.request
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q

from app01.models import Book, BorrowRecord, Knowledge, ReadingTask
from app01.utils import rbac


# ============================ 本地规则引擎 ============================
def _book_line(book):
    """把一本书压缩成一行可读文本。"""
    return (f'《{book.title}》 {book.author}｜{book.category.code:02d}'
            f'{book.category.short_name}｜可借 {book.available_copies} 册｜'
            f'馆藏位置 {book.location or "未标注"}')


def _answer_available_books(user, limit=8):
    """回答「有哪些书可以借」。分区管理员优先列自己分区。"""
    qs = Book.objects.filter(available_copies__gt=0).select_related('category')
    kind, value = rbac.get_scope_for_user(user)
    if kind == 'category':
        qs = qs.filter(category_id__in=value)
    rows = qs.order_by('-available_copies', 'title')[:limit]
    if not rows:
        return '当前没有可借图书，馆藏可能已全部借出，请稍后再来查看。'
    lines = '\n'.join(f'{i + 1}. {_book_line(b)}' for i, b in enumerate(rows))
    total = qs.count()
    return (f'目前共有 {total} 种图书可借，其中推荐这几本：\n{lines}\n'
            f'你的借阅额度为 {user.quota_limit} 册、单次借期 {user.loan_days} 天。')


def _answer_book_query(user, keyword):
    """按书名/作者/ISBN 模糊检索图书，并回答能否借、能借多久。"""
    qs = Book.objects.select_related('category').filter(
        Q(title__icontains=keyword) | Q(author__icontains=keyword) |
        Q(isbn__icontains=keyword)
    )[:6]
    if not qs:
        return f'没有找到与「{keyword}」相关的图书，可以换个书名或作者再试试。'
    lines = []
    for b in qs:
        state = f'可借 {b.available_copies} 册' if b.is_available else '已全部借出'
        lines.append(f'《{b.title}》（{b.author}）｜{b.category.code:02d}'
                     f'{b.category.name}｜{state}｜馆藏位置 {b.location or "未标注"}')
    extra = ''
    available = [b for b in qs if b.is_available]
    if available:
        extra = (f'\n以《{available[0].title}》为例：你现在最多还能借 '
                 f'{user.borrowable_count} 册，单次借期 {user.loan_days} 天，'
                 f'到期前可续借 1 次。')
    return '为你查到以下图书：\n' + '\n'.join(lines) + extra


def _answer_my_borrows(user):
    """回答「我借了什么、什么时候还」。"""
    rows = user.borrows.filter(status=BorrowRecord.STATUS_BORROWING).select_related('book')
    if not rows:
        return (f'你当前没有在借图书。可借额度 {user.quota_limit} 册，'
                f'单次借期 {user.loan_days} 天，随时可以去馆藏里挑书。')
    from django.utils import timezone
    lines = []
    for r in rows:
        overdue = r.overdue_days
        if overdue:
            tail = f'已逾期 {overdue} 天，尽快归还'
        else:
            tail = f'距应还还有 {(r.due_date - timezone.localdate()).days} 天'
        lines.append(f'《{r.book.title}》 应还 {r.due_date}（{tail}）')
    return (f'你当前在借 {rows.count()} 册（额度 {user.quota_limit} 册）：\n'
            + '\n'.join(lines))


def _answer_rules(user):
    """借阅规则速查。"""
    return (f'本馆借阅规则如下：\n'
            f'· 单次借期：{user.loan_days} 天（完成借阅任务还能延长）\n'
            f'· 同时可借：{user.quota_limit} 册（完成任务可提升）\n'
            f'· 续借：到期前可续借 1 次，每次延长 {user.loan_days} 天\n'
            f'· 逾期：每天 0.2 元，单册封顶 20 元，逾期期间暂停借阅\n'
            f'· 办理方式：到所属分区服务台由分区管理员登记借出')


def _answer_task(user):
    """任务相关问答。"""
    rows = ReadingTask.objects.filter(is_active=True)[:3]
    if not rows:
        return '当前没有进行中的借阅任务，关注公告即可。'
    lines = [f'《{t.title}》：{t.start_date} 至 {t.end_date}，'
             f'借满 {t.target_count} 册可领 +{t.reward_quota} 册额度、'
             f'+{t.reward_days} 天借期' for t in rows]
    return '当前任务：\n' + '\n'.join(lines)


def _answer_category_books(user, code):
    """按分区编号推荐图书。"""
    qs = Book.objects.filter(category__code=code, available_copies__gt=0)[:8]
    if not qs:
        return f'{code:02d} 分区暂时没有可借图书。'
    from app01.models import Category
    cat = Category.objects.filter(code=code).first()
    return (f'{cat.code:02d} {cat.name} 分区可借图书：\n'
            + '\n'.join(f'· {_book_line(b)}' for b in qs))


def local_answer(user, question):
    """本地规则引擎入口：按关键词判断意图。"""
    q = question.strip()
    if not q:
        return '请问你想了解馆藏、借阅规则，还是自己的借阅情况？'

    # 1) 我的借阅
    if re.search(r'我.{0,4}(借了|借的|在借|已经借|什么时候还|还书|借阅记录|借过)', q):
        return _answer_my_borrows(user)

    # 2) 借期 / 额度 / 规则
    if re.search(r'多久|几天|借期|期限|几本|额度|册数|规则|怎么借|如何借|逾期|罚款|续借', q):
        # 若同时问「我借了哪些」，优先回答个人借阅
        if re.search(r'哪些|什么书', q) and re.search(r'我', q):
            return _answer_my_borrows(user) + '\n\n' + _answer_rules(user)
        return _answer_rules(user)

    # 3) 任务
    if re.search(r'任务|奖励|提升', q):
        return _answer_task(user) + f'\n你当前额度：{user.quota_limit} 册 / {user.loan_days} 天。'

    # 4) 指定分区
    m = re.search(r'(\d{1,2})\s*(区|分区|类)', q)
    if m:
        code = int(m.group(1))
        if 1 <= code <= 22:
            return _answer_category_books(user, code)

    # 5) 可以借哪些
    if re.search(r'哪些|有什么|推荐|可借|能借|书目|书单', q):
        # 若句子里带了书名关键词，优先走检索
        title_kw = re.sub(r'哪些|有什么|可以|能|借|吗|？|\?|图书|书|推荐|想看', '', q).strip()
        if len(title_kw) >= 2:
            found = _answer_book_query(user, title_kw)
            if '没有找到' not in found:
                return found
        return _answer_available_books(user)

    # 6) 默认当作书名检索
    return _answer_book_query(user, q[:40])


# ============================ 大模型 ============================
def _build_context(user, question):
    """拼提示词上下文：分区对照 + 馆藏概况 + 相关图书 + 规则知识库。"""
    from app01.models import Category

    book_qs = Book.objects.select_related('category')
    if len(question) >= 2:
        book_qs = book_qs.filter(
            Q(title__icontains=question[:6]) | Q(author__icontains=question[:6]) |
            Q(category__name__icontains=question[:4])
        )
    samples = list(book_qs.filter(available_copies__gt=0)[:8]) or list(
        Book.objects.filter(available_copies__gt=0)[:8])
    # 问题里点到某个分区时，优先把该分区可借的书喂给模型，避免它说"没有书"
    hit = re.search(r'(\d{1,2})\s*(区|分区|类)', question)
    if hit and 1 <= int(hit.group(1)) <= 22:
        cat_samples = list(Book.objects.filter(
            category__code=int(hit.group(1)), available_copies__gt=0)[:8])
        if cat_samples:
            samples = cat_samples

    knowledge = Knowledge.objects.all()[:12]
    parts = [
        '本馆按《中图法》分为 22 个分区，编号对照如下（读者说的「N 分区」就是编号 N）：',
        '；'.join(f'{c.code}={c.name}' for c in Category.objects.order_by('code')),
        f'馆藏总量：{Book.objects.count()} 种，可借 '
        f'{Book.objects.filter(available_copies__gt=0).count()} 种',
        '可借图书样例：',
    ]
    parts += [_book_line(b) for b in samples]
    parts.append('规则知识库：')
    parts += [f'- {k.title}：{k.content}' for k in knowledge]
    parts.append(f'当前用户：{user.display_name}，可借额度 {user.quota_limit} 册，'
                 f'借期 {user.loan_days} 天，在借 {user.current_borrow_count} 册')
    return '\n'.join(parts)


def remote_answer(user, question):
    """调用 OpenAI 兼容接口；未配置 Key 或失败时返回 (None, 原因)。"""
    if not settings.AI_API_KEY:
        return None, '未配置 AI_API_KEY'
    payload = {
        'model': settings.AI_MODEL,
        'messages': [
            {'role': 'system',
             'content': ('你是大学图书馆的智能馆员。只依据给定的馆藏与规则回答，'
                         '不确定时明确说明，不要编造书名或数据。'
                         '回答分区问题必须以给定的 22 个分区编号对照为准，'
                         '不得自行猜测类目名称。'
                         '凡涉及「我能借几本 / 能借多久 / 我的额度」这类个人问题，'
                         '必须以资料中【当前用户】给出的额度、借期和已借册数为准，'
                         '不得使用规则库里的「默认 5 册 / 30 天」等通用值。'
                         '回答控制在 200 字内，可分条列出。')},
            {'role': 'user',
             'content': f'【馆藏与规则资料】\n{_build_context(user, question)}\n\n'
                        f'【读者问题】{question}'},
        ],
        'temperature': 0.4,
    }
    req = urllib.request.Request(
        settings.AI_BASE_URL.rstrip('/') + '/chat/completions',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json',
                 'Authorization': f'Bearer {settings.AI_API_KEY}'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=settings.AI_TIMEOUT) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        text = (data['choices'][0]['message']['content'] or '').strip()
        if not text:
            return None, '模型返回为空'
        return text, None
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError) as e:
        return None, f'大模型调用失败：{e}'


def ask(user, question):
    """统一入口：先尝试大模型，失败回退本地。返回 (回答, 来源)。"""
    text, _err = remote_answer(user, question)
    if text:
        return text, 'ai'
    return local_answer(user, question), 'local'
