"""后台管理（Django Admin）注册，便于直接在 admin 里核对数据。"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from app01 import models


@admin.register(models.User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'name', 'city', 'quota_limit', 'loan_days', 'is_superuser')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('图书馆信息', {'fields': ('name', 'phone', 'city', 'roles',
                                    'quota_limit', 'loan_days', 'avatar')}),
    )


@admin.register(models.Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'short_name', 'manager')
    list_select_related = ('manager',)


@admin.register(models.Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'total_copies', 'available_copies', 'price')
    list_filter = ('category',)
    search_fields = ('title', 'author', 'isbn')


@admin.register(models.BorrowRecord)
class BorrowAdmin(admin.ModelAdmin):
    list_display = ('reader', 'book', 'borrow_date', 'due_date', 'status')
    list_filter = ('status',)


admin.site.register([models.City, models.Permission, models.Role,
                     models.Announcement, models.ReadingTask,
                     models.TaskProgress, models.Order, models.LibraryFile,
                     models.Knowledge])
admin.site.site_header = '云图书馆 · 数据后台'
admin.site.site_title = '云图书馆'
