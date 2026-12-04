"""初始化基础数据：权限、角色、22 个图书分区、城市、问答知识库、默认账号。

用法：python manage.py init_data
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from app01 import models

# ============ 22 个中图法基本大类 ============
CATEGORIES = [
    (1, '马克思主义、列宁主义、毛泽东思想、邓小平理论', '马列'),
    (2, '哲学、宗教', '哲学'),
    (3, '社会科学总论', '社科'),
    (4, '政治、法律', '政治'),
    (5, '军事', '军事'),
    (6, '经济', '经济'),
    (7, '文化、科学、教育、体育', '文教'),
    (8, '语言、文字', '语言'),
    (9, '文学', '文学'),
    (10, '艺术', '艺术'),
    (11, '历史、地理', '史地'),
    (12, '自然科学总论', '自然'),
    (13, '数理科学和化学', '数理'),
    (14, '天文学、地球科学', '天文'),
    (15, '生物科学', '生物'),
    (16, '医药、卫生', '医药'),
    (17, '农业科学', '农业'),
    (18, '工业技术', '工业'),
    (19, '交通运输', '交通'),
    (20, '航空、航天', '航空'),
    (21, '环境科学、安全科学', '环境'),
    (22, '综合性图书', '综合'),
]

# ============ 权限点（code, 名称, 分组） ============
PERMISSIONS = [
    ('index', '查看首页', '基础'),
    ('ai_assistant', '使用 AI 助手', '基础'),
    ('book_list', '查看馆藏', '馆藏'),
    ('book_add', '图书入库', '馆藏'),
    ('book_edit', '编辑图书', '馆藏'),
    ('book_del', '下架图书', '馆藏'),
    ('category_list', '查看分区', '馆藏'),
    ('borrow_list', '查看借阅记录', '流通'),
    ('borrow_add', '办理借出', '流通'),
    ('borrow_return', '办理归还/续借', '流通'),
    ('borrow_my', '查看我的借阅', '流通'),
    ('announcement_list', '查看公告', '公告'),
    ('announcement_add', '发布公告', '公告'),
    ('announcement_edit', '编辑公告', '公告'),
    ('announcement_del', '删除公告', '公告'),
    ('announcement_top', '公告置顶', '公告'),
    ('task_list', '查看任务', '任务'),
    ('task_add', '发布任务', '任务'),
    ('task_edit', '编辑任务', '任务'),
    ('order_list', '查看经费订单', '经费'),
    ('order_add', '提交经费申请', '经费'),
    ('order_approve', '审批经费', '经费'),
    ('upload', '文件上传', '资料'),
    ('city_list', '查看城市列表', '资料'),
    ('city_edit', '维护城市', '资料'),
    ('chart', '查看数据统计', '统计'),
    ('user_list', '查看用户', '系统'),
    ('user_add', '新增用户', '系统'),
    ('user_edit', '编辑用户', '系统'),
    ('user_del', '删除用户', '系统'),
    ('role_list', '查看角色', '系统'),
    ('role_edit', '维护角色', '系统'),
]

ROLE_PERMS = {
    'super': [p[0] for p in PERMISSIONS],
    'librarian': [
        'index', 'ai_assistant', 'book_list', 'book_add', 'book_edit', 'book_del',
        'category_list', 'borrow_list', 'borrow_add', 'borrow_return', 'borrow_my',
        'announcement_list', 'announcement_add', 'announcement_edit',
        'announcement_del', 'announcement_top', 'task_list', 'task_add', 'task_edit',
        'order_list', 'order_add', 'upload', 'city_list', 'city_edit',
        'chart', 'role_list',
    ],
    'reader': [
        'index', 'ai_assistant', 'book_list', 'category_list',
        'borrow_my', 'announcement_list', 'task_list', 'city_list',
    ],
}

CITIES = [
    ('北京', '北京市', '110000', 1), ('上海', '上海市', '310000', 2),
    ('广州', '广东省', '440100', 3), ('深圳', '广东省', '440300', 4),
    ('成都', '四川省', '510100', 5), ('重庆', '重庆市', '500000', 6),
    ('杭州', '浙江省', '330100', 7), ('南京', '江苏省', '320100', 8),
    ('武汉', '湖北省', '420100', 9), ('西安', '陕西省', '610100', 10),
    ('天津', '天津市', '120000', 11), ('苏州', '江苏省', '320500', 12),
    ('长沙', '湖南省', '430100', 13), ('郑州', '河南省', '410100', 14),
    ('青岛', '山东省', '370200', 15), ('昆明', '云南省', '530100', 16),
    ('哈尔滨', '黑龙江省', '230100', 17), ('厦门', '福建省', '350200', 18),
    ('宁波', '浙江省', '330200', 19), ('合肥', '安徽省', '340100', 20),
    ('乌鲁木齐', '新疆维吾尔自治区', '650100', 21),
    ('拉萨', '西藏自治区', '540100', 22),
]

KNOWLEDGE = [
    ('借阅册数与借期',
     '在读学生默认可同时借阅 5 册，单次借期 30 天。完成借阅任务后，'
     '可借册数和借期会相应提升。逾期未还期间暂停新的借阅。', '借几本 借期 多久 额度'),
    ('续借规则',
     '每册图书在到期前可续借 1 次，续借后应还日期在当前借期基础上顺延。'
     '已逾期的图书不能续借，需先归还并缴纳罚金。', '续借 延期 延长'),
    ('逾期处理',
     '逾期每天按 0.2 元计收罚金，单册封顶 20 元。归还在所属分区服务台办理，'
     '缴清罚金后恢复正常借阅权限。', '逾期 罚款 罚金 超期'),
    ('开放时间',
     '周一至周五 08:00-22:00，周六周日 09:00-21:00，法定节假日另行公告。'
     '22 个分区阅览室与总服务台同步开放。', '开放 时间 几点 闭馆'),
    ('如何借书',
     '在馆藏中检索到可借图书后，到该书所属分区的服务台出示校园卡，'
     '由分区管理员登记借出，系统自动计算应还日期。', '怎么借 如何借 流程 借书'),
    ('分区设置',
     '全馆按《中图法》分为 22 个基本大类，每个分区设一名分区管理员，'
     '负责本区图书入库、借还与秩序维护；馆长统一管理全馆。', '分区 22 中图法 分类'),
    ('任务奖励',
     '图书馆定期发布借阅任务，读者在任务周期内借满指定册数，'
     '即可领取「可借册数 + N」与「借期 + N 天」的奖励。', '任务 奖励 借阅任务'),
    ('图书损毁赔偿',
     '图书污损或遗失按图书定价赔偿；成套图书遗失其中一册，'
     '按整套价格赔偿。赔偿费用通过经费订单登记。', '损坏 遗失 赔偿 丢书'),
]


class Command(BaseCommand):
    help = '初始化图书馆基础数据'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1) 权限
        for code, name, group in PERMISSIONS:
            models.Permission.objects.update_or_create(
                code=code, defaults={'name': name, 'group': group})
        self.stdout.write(f'权限点：{models.Permission.objects.count()} 个')

        # 2) 角色
        role_defs = [
            ('馆长', 'super', True, '超级管理员，管理全馆事务'),
            ('分区管理员', 'librarian', True, '负责单个分区的图书与借阅'),
            ('读者', 'reader', False, '在校师生，可借阅图书'),
        ]
        for name, code, is_manager, desc in role_defs:
            role, _ = models.Role.objects.update_or_create(
                code=code, defaults={'name': name, 'is_manager': is_manager,
                                     'description': desc})
            perms = models.Permission.objects.filter(code__in=ROLE_PERMS[code])
            role.permissions.set(perms)
        self.stdout.write(f'角色：{models.Role.objects.count()} 个')

        # 3) 22 个分区
        for code, name, short in CATEGORIES:
            models.Category.objects.update_or_create(
                code=code, defaults={'name': name, 'short_name': short})
        self.stdout.write(f'图书分区：{models.Category.objects.count()} 个')

        # 4) 城市
        for name, province, code, sort in CITIES:
            models.City.objects.update_or_create(
                name=name, defaults={'province': province, 'code': code, 'sort': sort})
        self.stdout.write(f'城市：{models.City.objects.count()} 个')

        # 5) 知识库
        if not models.Knowledge.objects.exists():
            models.Knowledge.objects.bulk_create([models.Knowledge(
                title=t, content=c, keywords=k, sort=i * 10)
                for i, (t, c, k) in enumerate(KNOWLEDGE, start=1)])
        self.stdout.write(f'问答知识：{models.Knowledge.objects.count()} 条')

        # 6) 账号：馆长 + 22 个分区管理员 + 5 个读者
        librarian_role = models.Role.objects.get(code='librarian')
        reader_role = models.Role.objects.get(code='reader')
        super_role = models.Role.objects.get(code='super')

        admin, created = models.User.objects.get_or_create(
            username='admin',
            defaults={'name': '张馆长', 'is_staff': True, 'is_superuser': True,
                      'quota_limit': 20, 'loan_days': 60,
                      'city': models.City.objects.filter(name='成都').first()})
        admin.set_password('admin123')
        admin.is_superuser = True
        admin.is_staff = True
        admin.save()
        admin.roles.set([super_role])

        for code, name, short in CATEGORIES:
            username = f'lib{code:02d}'
            user, _ = models.User.objects.get_or_create(
                username=username,
                defaults={'name': f'{name.split("、")[0]}管理员',
                          'quota_limit': 10, 'loan_days': 45})
            user.set_password('123456')
            user.is_staff = True
            user.save()
            user.roles.set([librarian_role])
            models.Category.objects.filter(code=code).update(manager=user)

        reader_names = [('reader01', '李思远', '成都'), ('reader02', '王雨桐', '杭州'),
                        ('reader03', '陈默', '北京'), ('reader04', '赵晓晴', '广州'),
                        ('reader05', '刘一鸣', '西安')]
        for username, name, city_name in reader_names:
            user, _ = models.User.objects.get_or_create(
                username=username, defaults={'name': name, 'quota_limit': 5, 'loan_days': 30})
            user.set_password('123456')
            user.city = models.City.objects.filter(name=city_name).first()
            user.save()
            user.roles.set([reader_role])

        self.stdout.write(self.style.SUCCESS(
            '初始化完成：admin/admin123（馆长），lib01~lib22/123456（分区管理员），'
            'reader01~reader05/123456（读者）'))
