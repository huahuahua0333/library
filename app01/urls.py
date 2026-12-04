"""app01 路由。"""
from django.urls import path

from app01.views import (account, ai, announcement, book, borrow, city,
                         dashboard, order, task, upload, user)

urlpatterns = [
    # 概览 / 认证
    path('', dashboard.home),
    path('index/', dashboard.index),
    path('login/', account.login),
    path('logout/', account.logout),
    path('captcha/', account.captcha),
    path('403/', account.forbidden),
    path('profile/', account.profile),

    # 图书与分区
    path('book/list/', book.book_list),
    path('book/<int:pk>/', book.book_detail),
    path('book/add/', book.book_add),
    path('book/edit/<int:pk>/', book.book_edit),
    path('book/del/<int:pk>/', book.book_del),
    path('category/list/', book.category_list),
    path('category/assign/<int:pk>/', book.category_assign),

    # 借阅
    path('borrow/list/', borrow.borrow_list),
    path('borrow/add/', borrow.borrow_add),
    path('borrow/return/<int:pk>/', borrow.borrow_return),
    path('borrow/renew/<int:pk>/', borrow.borrow_renew),
    path('borrow/my/', borrow.my_borrows),

    # 公告
    path('announcement/list/', announcement.announcement_list),
    path('announcement/add/', announcement.announcement_add),
    path('announcement/edit/<int:pk>/', announcement.announcement_edit),
    path('announcement/del/<int:pk>/', announcement.announcement_del),
    path('announcement/top/<int:pk>/', announcement.announcement_toggle_top),

    # 任务
    path('task/list/', task.task_list),
    path('task/add/', task.task_add),
    path('task/edit/<int:pk>/', task.task_edit),
    path('task/del/<int:pk>/', task.task_del),
    path('task/claim/<int:pk>/', task.task_claim),

    # 经费订单
    path('order/list/', order.order_list),
    path('order/add/', order.order_add),
    path('order/action/<int:pk>/<str:action>/', order.order_action),

    # 文件资料
    path('upload/list/', upload.upload_list),
    path('upload/form/', upload.upload_form),
    path('upload/del/<int:pk>/', upload.upload_delete),

    # 城市
    path('city/list/', city.city_list),
    path('city/add/', city.city_add),
    path('city/edit/<int:pk>/', city.city_edit),
    path('city/del/<int:pk>/', city.city_del),

    # 用户与角色
    path('user/list/', user.user_list),
    path('user/add/', user.user_add),
    path('user/edit/<int:pk>/', user.user_edit),
    path('user/reset-pwd/<int:pk>/', user.user_reset_pwd),
    path('user/del/<int:pk>/', user.user_del),
    path('role/list/', user.role_list),
    path('role/add/', user.role_add),
    path('role/edit/<int:pk>/', user.role_edit),
    path('role/del/<int:pk>/', user.role_del),

    # 统计
    path('chart/', dashboard.chart),
    path('chart/category/', dashboard.data_category),
    path('chart/monthly/', dashboard.data_monthly),
    path('chart/top/', dashboard.data_top_books),
    path('chart/city/', dashboard.data_city),
    path('chart/status/', dashboard.data_status),

    # AI 助手
    path('ai/', ai.assistant),
    path('ai/ask/', ai.ask_api),
]
