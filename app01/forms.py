"""表单与校验。

所有新增/编辑都走 ModelForm，保证前后端口径一致：
- 图书：可借册数不得超过总册数，库存自动推算；
- 借阅：校验读者额度、图书库存，重复借同一本未还的书会被拦截；
- 用户：密码只在新增时必填，编辑留空表示不修改。
"""
import re

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from app01 import models


class StyledFormMixin:
    """统一给所有控件加 CSS 类，模板里就不用逐个写样式。"""

    def _style(self):
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'checkbox')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'select')
            else:
                widget.attrs.setdefault('class', 'input')
            if isinstance(widget, (forms.TextInput, forms.EmailInput,
                                   forms.PasswordInput, forms.NumberInput,
                                   forms.Textarea, forms.DateInput)):
                widget.attrs.setdefault('placeholder', field.label or name)


# ============================ 图书 ============================
class BookForm(StyledFormMixin, forms.ModelForm):
    """图书表单。"""

    class Meta:
        model = models.Book
        fields = ['isbn', 'title', 'author', 'publisher', 'category', 'price',
                  'total_copies', 'location', 'publish_date', 'cover', 'summary']
        widgets = {
            'publish_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'summary': forms.Textarea(attrs={'rows': 4}),
            'price': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'total_copies': forms.NumberInput(attrs={'min': '1'}),
        }
        labels = {
            'isbn': 'ISBN', 'title': '书名', 'author': '作者',
            'publisher': '出版社', 'category': '所属分区', 'price': '定价（元）',
            'total_copies': '总册数', 'location': '馆藏位置',
            'publish_date': '出版日期', 'cover': '封面图片', 'summary': '内容简介',
        }

    def __init__(self, *args, **kwargs):
        # categories：分区管理员只能维护自己分区，由视图传入
        categories = kwargs.pop('categories', None)
        super().__init__(*args, **kwargs)
        if categories is not None:
            self.fields['category'].queryset = categories
        self.fields['publish_date'].input_formats = ['%Y-%m-%d']
        self._style()

    def clean_isbn(self):
        isbn = (self.cleaned_data.get('isbn') or '').strip().replace('-', '')
        if not isbn:
            raise ValidationError('ISBN 不能为空')
        if not re.match(r'^[0-9Xx]{10,17}$', isbn):
            raise ValidationError('ISBN 只能包含 10-17 位数字（末位可为 X）')
        qs = models.Book.objects.filter(isbn=isbn)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError('该 ISBN 已入库，请勿重复添加')
        return isbn

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if len(title) < 1:
            raise ValidationError('书名不能为空')
        return title

    def clean_total_copies(self):
        total = self.cleaned_data.get('total_copies')
        if total is None or total < 1:
            raise ValidationError('总册数至少为 1 册')
        if total > 999:
            raise ValidationError('单种图书总册数不能超过 999')
        return total

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is not None and price < 0:
            raise ValidationError('定价不能为负数')
        return price


class BookSearchForm(forms.Form):
    """图书检索（GET）。"""

    q = forms.CharField(required=False, label='关键词',
                        widget=forms.TextInput(attrs={
                            'class': 'input', 'placeholder': '书名 / 作者 / ISBN'}))
    category = forms.ModelChoiceField(
        required=False, label='分区', queryset=models.Category.objects.all(),
        empty_label='全部分区', widget=forms.Select(attrs={'class': 'select'}))
    only_available = forms.BooleanField(
        required=False, label='仅看可借',
        widget=forms.CheckboxInput(attrs={'class': 'checkbox'}))


# ============================ 借阅 ============================
class BorrowForm(StyledFormMixin, forms.ModelForm):
    """借出登记。读者与图书的可选范围由视图按权限收窄。"""

    class Meta:
        model = models.BorrowRecord
        fields = ['reader', 'book', 'borrow_date', 'remark']
        widgets = {
            'borrow_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }
        labels = {'reader': '借阅人', 'book': '图书', 'borrow_date': '借出日期',
                  'remark': '备注'}

    def __init__(self, *args, **kwargs):
        readers = kwargs.pop('readers', None)
        books = kwargs.pop('books', None)
        super().__init__(*args, **kwargs)
        if readers is not None:
            self.fields['reader'].queryset = readers
        if books is not None:
            self.fields['book'].queryset = books
        self.fields['borrow_date'].input_formats = ['%Y-%m-%d']
        self._style()

    def clean(self):
        cleaned = super().clean()
        reader = cleaned.get('reader')
        book = cleaned.get('book')
        if not reader or not book:
            return cleaned

        # 1) 额度校验：在借册数已达上限则不允许再借
        if reader.borrowable_count <= 0:
            raise ValidationError(
                f'{reader.display_name} 已达可借上限（{reader.quota_limit} 册），请先归还')

        # 2) 库存校验
        if book.available_copies <= 0:
            raise ValidationError(f'《{book.title}》已全部借出，暂时无法办理')

        # 3) 同一本书未归还不可重复借
        if models.BorrowRecord.objects.filter(
                reader=reader, book=book, status=models.BorrowRecord.STATUS_BORROWING).exists():
            raise ValidationError(f'{reader.display_name} 已借有《{book.title}》且未归还')

        # 4) 逾期未还暂停借阅
        if models.BorrowRecord.objects.filter(
                reader=reader, status=models.BorrowRecord.STATUS_BORROWING,
                due_date__lt=cleaned.get('borrow_date') or timezone.localdate()
        ).exists():
            raise ValidationError('该读者存在逾期未还图书，需先归还后才能继续借阅')
        return cleaned


# ============================ 公告 / 任务 ============================
class AnnouncementForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = models.Announcement
        fields = ['title', 'content', 'scope', 'is_top']
        widgets = {'content': forms.Textarea(attrs={'rows': 6})}
        labels = {'title': '公告标题', 'content': '公告内容',
                  'scope': '可见范围', 'is_top': '置顶显示'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise ValidationError('公告标题不能为空')
        return title

    def clean_content(self):
        content = (self.cleaned_data.get('content') or '').strip()
        if len(content) < 5:
            raise ValidationError('公告内容至少 5 个字')
        return content


class TaskForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = models.ReadingTask
        fields = ['title', 'detail', 'target_count', 'reward_quota',
                  'reward_days', 'start_date', 'end_date', 'is_active']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'end_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'detail': forms.Textarea(attrs={'rows': 4}),
            'target_count': forms.NumberInput(attrs={'min': '1', 'max': '50'}),
            'reward_quota': forms.NumberInput(attrs={'min': '0', 'max': '20'}),
            'reward_days': forms.NumberInput(attrs={'min': '0', 'max': '90'}),
        }
        labels = {'title': '任务名称', 'detail': '任务说明',
                  'target_count': '目标借阅册数', 'reward_quota': '奖励可借册数',
                  'reward_days': '奖励借期天数', 'start_date': '开始日期',
                  'end_date': '结束日期', 'is_active': '启用'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['start_date'].input_formats = ['%Y-%m-%d']
        self.fields['end_date'].input_formats = ['%Y-%m-%d']
        self._style()

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        if start and end and end < start:
            raise ValidationError('结束日期不能早于开始日期')
        return cleaned


# ============================ 经费订单 ============================
class OrderForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = models.Order
        fields = ['title', 'order_type', 'amount', 'remark']
        widgets = {'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0'})}
        labels = {'title': '事项名称', 'order_type': '经费类型',
                  'amount': '金额（元）', 'remark': '备注'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise ValidationError('金额必须大于 0')
        if amount > 1000000:
            raise ValidationError('单笔经费不能超过 100 万元，请拆分申请')
        return amount


# ============================ 文件资料 ============================
class LibraryFileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = models.LibraryFile
        fields = ['title', 'file', 'category', 'remark']
        labels = {'title': '资料名称', 'file': '选择文件',
                  'category': '资料类型', 'remark': '备注'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['file'].widget.attrs['class'] = 'file-input'
        self._style()

    def clean_file(self):
        f = self.cleaned_data.get('file')
        if not f:
            raise ValidationError('请选择要上传的文件')
        if f.size > 20 * 1024 * 1024:
            raise ValidationError('单个文件不能超过 20 MB')
        return f


# ============================ 城市 ============================
class CityForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = models.City
        fields = ['name', 'province', 'code', 'sort']
        labels = {'name': '城市名称', 'province': '所属省份',
                  'code': '行政区划代码', 'sort': '排序'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


# ============================ 用户 / 角色 ============================
class UserForm(StyledFormMixin, forms.ModelForm):
    """用户表单：新增时可设初始密码。"""

    password = forms.CharField(
        label='登录密码', required=False,
        widget=forms.PasswordInput(attrs={'class': 'input',
                                          'placeholder': '新增用户时必填，至少 6 位'}),
        help_text='编辑时留空表示不修改密码')

    class Meta:
        model = models.User
        fields = ['username', 'name', 'phone', 'city', 'roles',
                  'quota_limit', 'loan_days', 'avatar', 'is_active']
        labels = {'username': '登录账号', 'name': '真实姓名', 'phone': '手机号',
                  'city': '所在城市', 'roles': '角色', 'quota_limit': '可借册数',
                  'loan_days': '借期（天）', 'avatar': '头像', 'is_active': '启用账号'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['roles'].widget = forms.CheckboxSelectMultiple()
        self.fields['roles'].queryset = models.Role.objects.all()
        self.fields['roles'].required = False
        self._style()
        self.fields['roles'].widget.attrs.pop('class', None)

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not re.match(r'^[a-zA-Z0-9_]{3,20}$', username):
            raise ValidationError('账号需为 3-20 位字母、数字或下划线')
        return username

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        if phone and not re.match(r'^1[3-9]\d{9}$', phone):
            raise ValidationError('手机号格式不正确')
        return phone

    def clean_quota_limit(self):
        quota = self.cleaned_data.get('quota_limit')
        if quota is None or not 1 <= quota <= 30:
            raise ValidationError('可借册数需在 1-30 之间')
        return quota

    def clean_loan_days(self):
        days = self.cleaned_data.get('loan_days')
        if days is None or not 7 <= days <= 180:
            raise ValidationError('借期需在 7-180 天之间')
        return days

    def clean_password(self):
        pwd = self.cleaned_data.get('password')
        if pwd and len(pwd) < 6:
            raise ValidationError('密码至少 6 位')
        return pwd

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and not cleaned.get('password'):
            raise ValidationError('新增用户必须设置初始密码')
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        pwd = self.cleaned_data.get('password')
        if pwd:
            user.set_password(pwd)
        user.name = user.name or user.username
        if commit:
            user.save()
            self.save_m2m()
        return user


class RoleForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = models.Role
        fields = ['name', 'code', 'is_manager', 'description', 'permissions']
        labels = {'name': '角色名称', 'code': '角色编码', 'is_manager': '管理人员',
                  'description': '角色说明', 'permissions': '权限'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 权限按分组渲染成复选框（选项来自 field.queryset）
        self.fields['permissions'].widget = forms.CheckboxSelectMultiple()
        self.fields['permissions'].queryset = models.Permission.objects.all()
        self.fields['permissions'].label_from_instance = (
            lambda p: f'[{p.group}] {p.name}')
        self._style()
        self.fields['permissions'].widget.attrs.pop('class', None)


class ProfileForm(StyledFormMixin, forms.ModelForm):
    """个人资料：读者可改姓名、手机号、城市与头像。"""

    class Meta:
        model = models.User
        fields = ['name', 'phone', 'city', 'avatar']
        labels = {'name': '真实姓名', 'phone': '手机号',
                  'city': '所在城市', 'avatar': '头像'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        if phone and not re.match(r'^1[3-9]\d{9}$', phone):
            raise ValidationError('手机号格式不正确')
        return phone
