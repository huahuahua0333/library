"""自测脚本：以馆长 / 分区管理员 / 读者三种身份遍历页面。

用法：python selftest.py
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'lms.settings')
django.setup()

from django.test import Client  # noqa: E402

from app01 import models  # noqa: E402

PAGES = [
    '/index/', '/book/list/', '/category/list/', '/book/1/', '/borrow/list/',
    '/borrow/my/', '/announcement/list/', '/task/list/', '/order/list/',
    '/upload/list/', '/city/list/', '/user/list/', '/role/list/', '/chart/',
    '/ai/', '/profile/',
    '/book/add/', '/borrow/add/', '/announcement/add/', '/task/add/',
    '/order/add/', '/upload/form/', '/city/add/', '/user/add/', '/role/add/',
    '/chart/category/', '/chart/monthly/', '/chart/top/', '/chart/city/',
    '/chart/status/',
]


def run(username, pages):
    client = Client()
    client.force_login(models.User.objects.get(username=username))
    print(f'\n=== {username} ===')
    bad = 0
    for url in pages:
        try:
            resp = client.get(url, follow=True)
            status = resp.status_code
            if resp.redirect_chain:
                status = f'{status} -> {resp.redirect_chain[-1][0]}'
        except Exception as exc:  # noqa: BLE001
            print(f'  ERROR {url}: {exc}')
            bad += 1
            continue
        flag = 'OK ' if resp.status_code == 200 else 'BAD'
        if resp.status_code != 200:
            bad += 1
        print(f'  {flag} {url} [{status}]')
    return bad


total = 0
total += run('admin', PAGES)
total += run('lib09', [p for p in PAGES if '/*' not in p])
total += run('reader01', PAGES)

# AI 问答接口
client = Client()
client.force_login(models.User.objects.get(username='reader01'))
for q in ['现在有哪些书可以借', '我可以借几本能借多久', '红楼梦', '09 分区有什么书']:
    resp = client.post('/ai/ask/', data={'question': q})
    print(f'AI: {q} -> {resp.status_code} {resp.json().get("source")} '
          f'{[l for l in resp.json().get("data", "").splitlines()][:1]}')

print(f'\n异常页面数：{total}')
sys.exit(1 if total else 0)
