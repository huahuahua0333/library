"""数据模型。

设计要点（逻辑严谨性）：
1. 图书按《中图法》划分为 22 个分区（Category），每个分区可指定一名普通管理员
   （Category.manager 关联 User）。馆长是唯一的超级管理员（is_superuser=True）。
2. 自定义用户模型 User 继承 AbstractUser，额外保存真实姓名、所属城市、
   角色、当前可借数量 quota_limit 与借期 loan_days。
   后两者不是写死的常量：完成借阅任务后会自动增加，体现「任务奖励」闭环。
3. BorrowRecord 是借阅记录的唯一事实来源：库存 available_copies 在借出/归还时
   同步增减，逾期天数与罚金由 due_date、return_date 实时推导，不手工填写。
4. ReadingTask / TaskProgress 组成任务体系：系统按任务周期内的借阅数量自动判定
   完成，领取奖励后写入用户的额度与借期。
5. 所有金额（书价、经费）使用 Decimal，避免浮点误差。
"""
from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


# ============================ 基础数据 ============================
class City(models.Model):
    """城市：用于展示用户来自哪里（用户管理、城市列表页、地域分布图）。"""

    name = models.CharField('城市名称', max_length=32, unique=True)
    province = models.CharField('所属省份', max_length=32, blank=True)
    code = models.CharField('行政区划代码', max_length=16, blank=True)
    sort = models.IntegerField('排序', default=100)

    class Meta:
        db_table = 'lms_city'
        verbose_name = '城市'
        verbose_name_plural = verbose_name
        ordering = ['sort', 'id']

    def __str__(self):
        return self.name


class Permission(models.Model):
    """权限点（RBAC 最小单位），code 形如 'book_add'。"""

    code = models.CharField('权限编码', max_length=64, unique=True)
    name = models.CharField('权限名称', max_length=32)
    group = models.CharField('权限分组', max_length=32, default='其他')

    class Meta:
        db_table = 'lms_permission'
        verbose_name = '权限'
        verbose_name_plural = verbose_name
        ordering = ['group', 'id']

    def __str__(self):
        return self.name


class Role(models.Model):
    """角色：馆长、分区管理员、读者。

    is_manager=True 表示「管理人员」，只有管理人员才能查看角色管理页。
    """

    name = models.CharField('角色名称', max_length=32, unique=True)
    code = models.CharField('角色编码', max_length=32, unique=True)
    is_manager = models.BooleanField('是否管理人员', default=False)
    description = models.CharField('角色说明', max_length=128, blank=True)
    permissions = models.ManyToManyField(
        Permission, verbose_name='权限', blank=True, related_name='roles'
    )

    class Meta:
        db_table = 'lms_role'
        verbose_name = '角色'
        verbose_name_plural = verbose_name
        ordering = ['id']

    def __str__(self):
        return self.name


class User(AbstractUser):
    """自定义用户。

    quota_limit：当前最多可同时借阅的册数（默认 5，任务奖励可提升）。
    loan_days：当前单次借阅天数（默认 30，任务奖励可延长）。
    """

    name = models.CharField('真实姓名', max_length=32, blank=True)
    phone = models.CharField('手机号', max_length=11, blank=True)
    city = models.ForeignKey(
        City, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='所在城市', related_name='users'
    )
    roles = models.ManyToManyField(
        Role, verbose_name='角色', blank=True, related_name='users'
    )
    quota_limit = models.IntegerField('可借册数', default=5)
    loan_days = models.IntegerField('借阅天数', default=30)
    avatar = models.ImageField('头像', upload_to='avatars/', null=True, blank=True)
    create_time = models.DateTimeField('注册时间', auto_now_add=True)

    class Meta:
        db_table = 'lms_user'
        verbose_name = '用户'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        return self.name or self.username

    @property
    def role_codes(self):
        """当前用户的角色编码集合（带缓存，避免模板多次查询）。"""
        if not hasattr(self, '_role_code_cache'):
            self._role_code_cache = set(self.roles.values_list('code', flat=True))
        return self._role_code_cache

    @property
    def is_manager(self):
        """是否为管理人员（馆长或分区管理员），用于控制角色管理入口。"""
        return self.is_superuser or bool(self.roles.filter(is_manager=True))

    @property
    def role_names(self):
        return '、'.join(self.roles.values_list('name', flat=True)) or '未分配角色'

    @property
    def is_reader(self):
        """是否读者身份（用于「我的借阅」入口）。"""
        return 'reader' in self.role_codes

    @property
    def current_borrow_count(self):
        """当前未归还册数。"""
        return self.borrows.filter(status=BorrowRecord.STATUS_BORROWING).count()

    @property
    def borrowable_count(self):
        """还能再借几本（不小于 0）。"""
        return max(self.quota_limit - self.current_borrow_count, 0)

    @property
    def managed_categories(self):
        """该用户管理的分区（分区管理员）。"""
        return self.managed_category_set.all()

    def has_permission(self, code):
        """是否拥有某权限码；超级管理员默认全部拥有。"""
        if self.is_superuser:
            return True
        if not hasattr(self, '_perm_cache'):
            self._perm_cache = set(
                self.roles.values_list('permissions__code', flat=True)
            )
        return code in self._perm_cache


# ============================ 馆藏 ============================
class Category(models.Model):
    """《中图法》22 个基本大类，即图书馆的 22 个分区。"""

    code = models.IntegerField('分区编号', unique=True)
    name = models.CharField('分区名称', max_length=64)
    short_name = models.CharField('简称', max_length=16)
    description = models.CharField('分区说明', max_length=128, blank=True)
    manager = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='分区管理员', related_name='managed_category_set'
    )

    class Meta:
        db_table = 'lms_category'
        verbose_name = '图书分区'
        verbose_name_plural = verbose_name
        ordering = ['code']

    def __str__(self):
        return f'{self.code:02d} {self.name}'


class Book(models.Model):
    """图书。库存由借阅业务维护：available_copies <= total_copies。"""

    isbn = models.CharField('ISBN', max_length=20, unique=True)
    title = models.CharField('书名', max_length=128)
    author = models.CharField('作者', max_length=64)
    publisher = models.CharField('出版社', max_length=64, blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, verbose_name='所属分区',
        related_name='books'
    )
    price = models.DecimalField('价格', max_digits=8, decimal_places=2,
                                default=Decimal('0.00'))
    total_copies = models.IntegerField('总册数', default=1)
    available_copies = models.IntegerField('可借册数', default=1)
    location = models.CharField('馆藏位置', max_length=64, blank=True)
    publish_date = models.DateField('出版日期', null=True, blank=True)
    cover = models.ImageField('封面', upload_to='covers/', null=True, blank=True)
    summary = models.TextField('内容简介', blank=True)
    create_time = models.DateTimeField('入库时间', auto_now_add=True)

    class Meta:
        db_table = 'lms_book'
        verbose_name = '图书'
        verbose_name_plural = verbose_name
        ordering = ['-create_time', '-id']

    def __str__(self):
        return self.title

    @property
    def is_available(self):
        return self.available_copies > 0

    @property
    def borrow_count(self):
        """累计被借次数（用于排行榜）。"""
        return self.borrows.count()

    @property
    def stock_percent(self):
        """可借比例，用于库存进度条。"""
        if not self.total_copies:
            return 0
        return int(self.available_copies * 100 / self.total_copies)


# ============================ 借阅 ============================
class BorrowRecord(models.Model):
    """借阅记录。

    状态只有「借阅中 / 已归还」两种存量状态；是否逾期由 due_date 与当天比较得出，
    这样即使不跑定时任务，逾期状态也永远是最新的。
    """

    STATUS_BORROWING = 1
    STATUS_RETURNED = 2
    STATUS_CHOICES = (
        (STATUS_BORROWING, '借阅中'),
        (STATUS_RETURNED, '已归还'),
    )
    FINE_PER_DAY = Decimal('0.20')   # 逾期罚金：0.2 元/天
    FINE_LIMIT = Decimal('20.00')    # 单册罚金上限

    reader = models.ForeignKey(
        User, on_delete=models.PROTECT, verbose_name='借阅人', related_name='borrows'
    )
    book = models.ForeignKey(
        Book, on_delete=models.PROTECT, verbose_name='图书', related_name='borrows'
    )
    borrow_date = models.DateField('借出日期', default=timezone.localdate)
    due_date = models.DateField('应还日期')
    return_date = models.DateField('归还日期', null=True, blank=True)
    renew_count = models.IntegerField('续借次数', default=0)
    status = models.SmallIntegerField('状态', choices=STATUS_CHOICES,
                                      default=STATUS_BORROWING)
    fine = models.DecimalField('罚金', max_digits=8, decimal_places=2,
                               default=Decimal('0.00'))
    operator = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='办理管理员', related_name='operated_borrows'
    )
    remark = models.CharField('备注', max_length=128, blank=True)

    class Meta:
        db_table = 'lms_borrow'
        verbose_name = '借阅记录'
        verbose_name_plural = verbose_name
        ordering = ['-id']

    def __str__(self):
        return f'{self.reader.display_name} - {self.book.title}'

    @property
    def overdue_days(self):
        """逾期天数：未归还按今天算，已归按还书日算，未逾期为 0。"""
        end = self.return_date or timezone.localdate()
        if end <= self.due_date:
            return 0
        return (end - self.due_date).days

    @property
    def is_overdue(self):
        return self.status == self.STATUS_BORROWING and self.overdue_days > 0

    @property
    def display_status(self):
        """用于页面展示的三态：借阅中 / 已逾期 / 已归还。"""
        if self.status == self.STATUS_RETURNED:
            return 'returned'
        return 'overdue' if self.overdue_days > 0 else 'borrowing'

    @property
    def status_text(self):
        return {'borrowing': '借阅中', 'overdue': '已逾期', 'returned': '已归还'}[
            self.display_status]

    def compute_fine(self):
        """按逾期天数计算罚金，封顶 FINE_LIMIT。"""
        days = self.overdue_days
        if days <= 0:
            return Decimal('0.00')
        return min(self.FINE_PER_DAY * days, self.FINE_LIMIT)


# ============================ 公告 / 任务 ============================
class Announcement(models.Model):
    """公告：面向全馆或仅管理人员。"""

    SCOPE_ALL = 1
    SCOPE_MANAGER = 2
    SCOPE_CHOICES = ((SCOPE_ALL, '全体读者'), (SCOPE_MANAGER, '仅管理人员'))

    title = models.CharField('标题', max_length=64)
    content = models.TextField('内容')
    scope = models.SmallIntegerField('可见范围', choices=SCOPE_CHOICES,
                                     default=SCOPE_ALL)
    is_top = models.BooleanField('置顶', default=False)
    publisher = models.ForeignKey(
        User, on_delete=models.PROTECT, verbose_name='发布人',
        related_name='announcements'
    )
    create_time = models.DateTimeField('发布时间', auto_now_add=True)

    class Meta:
        db_table = 'lms_announcement'
        verbose_name = '公告'
        verbose_name_plural = verbose_name
        ordering = ['-is_top', '-create_time']

    def __str__(self):
        return self.title


class ReadingTask(models.Model):
    """借阅任务：在任务周期内借满 target_count 册，即可领取奖励。

    reward_quota：奖励可借册数（+N 本）
    reward_days：奖励借期延长（+N 天）
    """

    title = models.CharField('任务名称', max_length=64)
    detail = models.TextField('任务说明', blank=True)
    target_count = models.IntegerField('目标借阅册数', default=3)
    reward_quota = models.IntegerField('奖励可借册数', default=1)
    reward_days = models.IntegerField('奖励借期天数', default=7)
    start_date = models.DateField('开始日期', default=timezone.localdate)
    end_date = models.DateField('结束日期')
    is_active = models.BooleanField('是否启用', default=True)
    publisher = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='发布人', related_name='published_tasks'
    )
    create_time = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        db_table = 'lms_task'
        verbose_name = '借阅任务'
        verbose_name_plural = verbose_name
        ordering = ['-create_time']

    def __str__(self):
        return self.title

    @property
    def state(self):
        today = timezone.localdate()
        if today < self.start_date:
            return 'not_started'
        if today > self.end_date:
            return 'ended'
        return 'running'

    @property
    def state_text(self):
        return {'not_started': '未开始', 'ended': '已结束', 'running': '进行中'}[self.state]

    def progress_of(self, user):
        """某读者在本任务周期内的借阅册数（按借出日期统计）。"""
        return BorrowRecord.objects.filter(
            reader=user,
            borrow_date__gte=self.start_date,
            borrow_date__lte=self.end_date,
        ).count()


class TaskProgress(models.Model):
    """读者与任务的领取/完成记录。"""

    STATUS_DOING = 1
    STATUS_DONE = 2
    STATUS_CLAIMED = 3
    STATUS_CHOICES = (
        (STATUS_DOING, '进行中'),
        (STATUS_DONE, '已完成待领取'),
        (STATUS_CLAIMED, '奖励已发放'),
    )

    task = models.ForeignKey(ReadingTask, on_delete=models.CASCADE,
                             verbose_name='任务', related_name='progresses')
    reader = models.ForeignKey(User, on_delete=models.CASCADE,
                               verbose_name='读者', related_name='task_progresses')
    status = models.SmallIntegerField('状态', choices=STATUS_CHOICES,
                                      default=STATUS_DOING)
    completed_time = models.DateTimeField('完成时间', null=True, blank=True)
    claimed_time = models.DateTimeField('领取时间', null=True, blank=True)

    class Meta:
        db_table = 'lms_task_progress'
        verbose_name = '任务进度'
        verbose_name_plural = verbose_name
        unique_together = ('task', 'reader')
        ordering = ['-id']

    def __str__(self):
        return f'{self.reader.display_name} - {self.task.title}'


# ============================ 经费订单 / 文件 ============================
class Order(models.Model):
    """经费订单：采购、维修、环境改造等需要动用经费的事项。"""

    TYPE_CHOICES = (
        (1, '图书采购'),
        (2, '设备维修'),
        (3, '环境改造'),
        (4, '阅读活动'),
        (5, '其他支出'),
    )
    STATUS_PENDING = 1
    STATUS_APPROVED = 2
    STATUS_PAID = 3
    STATUS_REJECTED = 4
    STATUS_CHOICES = (
        (STATUS_PENDING, '待审批'),
        (STATUS_APPROVED, '已审批'),
        (STATUS_PAID, '已支付'),
        (STATUS_REJECTED, '已驳回'),
    )

    oid = models.CharField('经费单号', max_length=32, unique=True)
    title = models.CharField('事项名称', max_length=64)
    order_type = models.SmallIntegerField('经费类型', choices=TYPE_CHOICES, default=2)
    amount = models.DecimalField('金额', max_digits=10, decimal_places=2,
                                 default=Decimal('0.00'))
    status = models.SmallIntegerField('状态', choices=STATUS_CHOICES,
                                      default=STATUS_PENDING)
    applicant = models.ForeignKey(
        User, on_delete=models.PROTECT, verbose_name='申请人',
        related_name='orders'
    )
    approver = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='审批人', related_name='approved_orders'
    )
    remark = models.CharField('备注', max_length=255, blank=True)
    create_time = models.DateTimeField('申请时间', auto_now_add=True)

    class Meta:
        db_table = 'lms_order'
        verbose_name = '经费订单'
        verbose_name_plural = verbose_name
        ordering = ['-id']

    def __str__(self):
        return f'{self.oid} {self.title}'


class LibraryFile(models.Model):
    """文件资料：普通管理员与馆长可上传（规章制度、馆藏清单、培训资料等）。"""

    CATEGORY_CHOICES = (
        (1, '规章制度'),
        (2, '馆藏清单'),
        (3, '培训资料'),
        (4, '其他资料'),
    )

    title = models.CharField('资料名称', max_length=64)
    file = models.FileField('文件', upload_to='uploads/%Y/%m/')
    category = models.SmallIntegerField('资料类型', choices=CATEGORY_CHOICES, default=1)
    size = models.BigIntegerField('文件大小(字节)', default=0)
    uploader = models.ForeignKey(
        User, on_delete=models.PROTECT, verbose_name='上传人',
        related_name='uploaded_files'
    )
    remark = models.CharField('备注', max_length=128, blank=True)
    upload_time = models.DateTimeField('上传时间', auto_now_add=True)

    class Meta:
        db_table = 'lms_file'
        verbose_name = '文件资料'
        verbose_name_plural = verbose_name
        ordering = ['-id']

    def __str__(self):
        return self.title

    @property
    def size_text(self):
        """把字节数格式化成易读字符串。"""
        size = self.size or 0
        if size < 1024:
            return f'{size} B'
        if size < 1024 * 1024:
            return f'{size / 1024:.1f} KB'
        return f'{size / 1024 / 1024:.2f} MB'

    @property
    def ext(self):
        return self.file.name.rsplit('.', 1)[-1].lower() if '.' in self.file.name else 'file'


class Knowledge(models.Model):
    """AI 助手的本地知识库（借阅规则、开放时间等），保证无网络时也能回答。"""

    title = models.CharField('标题', max_length=64)
    content = models.TextField('内容')
    keywords = models.CharField('关键词', max_length=128, blank=True)
    sort = models.IntegerField('排序', default=100)

    class Meta:
        db_table = 'lms_knowledge'
        verbose_name = '问答知识'
        verbose_name_plural = verbose_name
        ordering = ['sort', 'id']

    def __str__(self):
        return self.title
