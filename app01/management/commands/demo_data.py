"""生成演示数据：图书、借阅记录、任务、公告、经费订单、示例资料。

用法：python manage.py demo_data
（需先执行 init_data）
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify

from app01 import models

# 每个分区 4 本示例书：(书名, 作者, 出版社, 定价, 册数)
BOOKS = {
    1: [('共产党宣言', '马克思、恩格斯', '人民出版社', 26, 5),
        ('资本论（第一卷）', '马克思', '人民出版社', 68, 4),
        ('毛泽东选集（第一卷）', '毛泽东', '人民出版社', 45, 6),
        ('邓小平文选（第三卷）', '邓小平', '人民出版社', 38, 4)],
    2: [('西方哲学史', '罗素', '商务印书馆', 88, 3),
        ('理想国', '柏拉图', '商务印书馆', 42, 4),
        ('论语译注', '杨伯峻', '中华书局', 36, 5),
        ('中国哲学简史', '冯友兰', '北京大学出版社', 55, 4)],
    3: [('社会学概论', '郑杭生', '中国人民大学出版社', 49, 4),
        ('乡土中国', '费孝通', '北京大学出版社', 32, 6),
        ('社会研究方法', '巴比', '清华大学出版社', 79, 3),
        ('乌合之众', '勒庞', '中央编译出版社', 29, 5)],
    4: [('政治学原理', '王惠岩', '高等教育出版社', 46, 4),
        ('宪法学', '张千帆', '法律出版社', 58, 3),
        ('民法典释义', '王利明', '中国法制出版社', 128, 3),
        ('国际关系史', '王绳祖', '世界知识出版社', 72, 2)],
    5: [('战争论', '克劳塞维茨', '商务印书馆', 96, 3),
        ('孙子兵法', '孙武', '中华书局', 28, 5),
        ('现代军事理论', '李炳彦', '国防大学出版社', 52, 3),
        ('第二次世界大战史', '李德哈特', '上海人民出版社', 110, 2)],
    6: [('经济学原理', '曼昆', '北京大学出版社', 128, 5),
        ('国富论', '亚当·斯密', '商务印书馆', 78, 3),
        ('微观经济学', '平狄克', '中国人民大学出版社', 89, 4),
        ('计量经济学导论', '伍德里奇', '清华大学出版社', 98, 3)],
    7: [('教育学基础', '十二校联合', '教育科学出版社', 48, 4),
        ('传播学概论', '郭庆光', '中国人民大学出版社', 45, 4),
        ('体育社会学', '卢元镇', '高等教育出版社', 39, 3),
        ('课程与教学论', '王策三', '人民教育出版社', 42, 3)],
    8: [('现代汉语', '黄伯荣', '高等教育出版社', 58, 5),
        ('古代汉语', '王力', '中华书局', 68, 4),
        ('新编英语语法教程', '章振邦', '上海外语教育出版社', 62, 4),
        ('语言学纲要', '叶蜚声', '北京大学出版社', 36, 3)],
    9: [('红楼梦', '曹雪芹', '人民文学出版社', 98, 6),
        ('百年孤独', '马尔克斯', '南海出版公司', 55, 4),
        ('鲁迅全集（第一卷）', '鲁迅', '人民文学出版社', 88, 3),
        ('中国现代文学三十年', '钱理群', '北京大学出版社', 65, 4)],
    10: [('艺术的故事', '贡布里希', '广西美术出版社', 168, 3),
         ('中国美术史', '洪再新', '中国美术学院出版社', 78, 2),
         ('音乐鉴赏', '王次炤', '高等教育出版社', 45, 3),
         ('电影艺术导论', '波德维尔', '北京大学出版社', 92, 3)],
    11: [('史记', '司马迁', '中华书局', 158, 4),
         ('中国通史', '吕思勉', '上海古籍出版社', 86, 3),
         ('世界地理', '王民主', '高等教育出版社', 46, 3),
         ('人文地理学', '顾朝林', '科学出版社', 58, 2)],
    12: [('自然科学概论', '刘克桓', '科学出版社', 42, 3),
         ('科学方法论', '林定夷', '中山大学出版社', 38, 3),
         ('系统论导引', '魏宏森', '清华大学出版社', 36, 2),
         ('自然辩证法', '恩格斯', '人民出版社', 33, 3)],
    13: [('高等数学（上册）', '同济大学', '高等教育出版社', 49, 8),
         ('线性代数', '同济大学', '高等教育出版社', 32, 8),
         ('概率论与数理统计', '盛骤', '高等教育出版社', 38, 6),
         ('大学物理（第一卷）', '马文蔚', '高等教育出版社', 45, 5)],
    14: [('天文学教程', '朱慈盛', '高等教育出版社', 56, 3),
         ('时间简史', '霍金', '湖南科学技术出版社', 45, 4),
         ('地球科学导论', '刘本培', '高等教育出版社', 52, 3),
         ('宇宙的琴弦', '格林', '湖南科学技术出版社', 58, 2)],
    15: [('普通生物学', '陈阅增', '高等教育出版社', 68, 5),
         ('分子生物学', '朱玉贤', '高等教育出版社', 72, 3),
         ('生态学', '李博', '高等教育出版社', 48, 3),
         ('遗传学', '刘祖洞', '高等教育出版社', 52, 4)],
    16: [('人体解剖学', '王怀星', '人民卫生出版社', 88, 4),
         ('生理学', '姚泰', '人民卫生出版社', 78, 4),
         ('药理学', '杨宝峰', '人民卫生出版社', 69, 3),
         ('临床医学概要', '陈文彬', '人民卫生出版社', 96, 2)],
    17: [('作物栽培学', '王树安', '中国农业出版社', 58, 3),
         ('土壤学', '黄昌勇', '中国农业出版社', 48, 3),
         ('园艺学概论', '陈俊愉', '中国农业出版社', 42, 2),
         ('农业经济学', '李秉龙', '中国农业大学出版社', 45, 2)],
    18: [('计算机网络', '谢希仁', '电子工业出版社', 59, 6),
         ('数据结构与算法', '严蔚敏', '清华大学出版社', 49, 6),
         ('机械设计基础', '杨可桢', '高等教育出版社', 55, 4),
         ('建筑工程概论', '赵志缙', '中国建筑工业出版社', 62, 3)],
    19: [('交通工程学', '任福田', '人民交通出版社', 52, 3),
         ('汽车构造', '陈家瑞', '机械工业出版社', 68, 4),
         ('铁路运输组织', '胡思继', '中国铁道出版社', 58, 3),
         ('城市轨道交通概论', '毛保华', '人民交通出版社', 46, 2)],
    20: [('空气动力学', '陈再新', '航空工业出版社', 78, 2),
         ('航天器设计', '闵桂荣', '中国宇航出版社', 98, 2),
         ('飞行原理', '杨华保', '西北工业大学出版社', 56, 3),
         ('民航概论', '刘得一', '中国民航出版社', 42, 3)],
    21: [('环境科学导论', '何强', '清华大学出版社', 48, 3),
         ('水污染控制工程', '高廷耀', '高等教育出版社', 62, 3),
         ('安全管理学', '吴穹', '煤炭工业出版社', 45, 2),
         ('生态修复技术', '李洪远', '化学工业出版社', 58, 2)],
    22: [('中国大百科全书', '编委会', '中国大百科全书出版社', 680, 2),
         ('百科全书（精选本）', '编委会', '中国大百科全书出版社', 320, 2),
         ('中国年鉴 2025', '年鉴社', '中国年鉴社', 260, 1),
         ('工具书使用方法', '詹德优', '北京图书馆出版社', 38, 2)],
}

ANNOUNCEMENTS = [
    ('关于 22 个分区管理员上岗的通知',
     '全馆按《中图法》划分为 22 个基本大类，每个分区已配备一名分区管理员，'
     '负责本区图书入库、借还登记与阅览秩序。读者可到对应分区服务台办理业务。',
     1, True),
    ('2026 秋季「书香校园」借阅任务上线',
     '本学期借阅任务已发布：在任务周期内借满 3 册，即可领取「可借册数 +1、'
     '借期 +7 天」奖励，欢迎读者到任务中心查看进度并领取。', 1, False),
    ('逾期罚金与续借规则调整说明',
     '自本月起，逾期罚金为每天 0.2 元、单册封顶 20 元；每册图书可续借 1 次。'
     '请读者关注应还日期，避免影响后续借阅。', 1, False),
    ('管理人员内部培训安排（仅管理人员可见）',
     '本周五 14:00 在总馆三楼会议室进行系统操作培训，内容包括图书入库、'
     '借还办理与经费申请流程，请各分区管理员准时参加。', 2, False),
]

TASKS = [
    ('秋季书香借阅任务', '在任务期内累计借阅 3 册图书，即可领取额度奖励。',
     3, 1, 7, 0, 40),
    ('深度阅读挑战', '借阅 6 册并按时归还，可同时获得额度与借期奖励。',
     6, 2, 15, 0, 60),
]

ORDERS = [
    ('三楼阅览区照明改造', 3, Decimal('8600.00'), 3, '更换 40 盏 LED 护眼灯'),
    ('自助借还机维修', 2, Decimal('1200.00'), 2, '扫码模块故障，需更换配件'),
    ('新书采购（文学类）', 1, Decimal('15000.00'), 1, '补充文学分区近三年新书'),
    ('世界读书日活动物料', 4, Decimal('2400.00'), 4, '展板、书签与活动奖品'),
]


class Command(BaseCommand):
    help = '生成图书馆演示数据'

    def handle(self, *args, **options):
        random.seed(2026)
        today = timezone.localdate()

        # ---------- 图书 ----------
        if models.Book.objects.exists():
            self.stdout.write('已存在图书数据，跳过图书生成')
        else:
            seq = 1
            for code, items in BOOKS.items():
                category = models.Category.objects.get(code=code)
                for title, author, publisher, price, copies in items:
                    isbn = f'9787111{seq:05d}'
                    models.Book.objects.create(
                        isbn=isbn, title=title, author=author, publisher=publisher,
                        category=category, price=Decimal(str(price)),
                        total_copies=copies, available_copies=copies,
                        location=f'{code:02d}区-{random.choice(["A", "B", "C"])}'
                                 f'{random.randint(1, 20):02d}架',
                        publish_date=today - timedelta(days=random.randint(300, 3000)),
                        summary=f'《{title}》是{category.name}分区的经典馆藏，'
                                f'由{author}著，{publisher}出版。',
                    )
                    seq += 1
            self.stdout.write(f'图书：{models.Book.objects.count()} 种')

        # ---------- 借阅记录 ----------
        if models.BorrowRecord.objects.exists():
            self.stdout.write('已存在借阅记录，跳过')
        else:
            readers = list(models.User.objects.filter(roles__code='reader'))
            books = list(models.Book.objects.all())
            # 热门池：覆盖 22 个分区的代表书，让排行榜更有层次
            hot_pool = books[::4] + books[1::8]

            for i in range(58):
                book = random.choice(hot_pool)
                if book.available_copies <= 0:
                    continue
                reader = random.choice(readers)
                op = models.User.objects.filter(
                    username='lib%02d' % book.category.code).first()

                # 1/4 未归还：多数正常在借，少量刻意逾期
                if i % 4 == 0:
                    if i % 12 == 0:
                        borrow_date = today - timedelta(days=random.randint(36, 62))
                    else:
                        borrow_date = today - timedelta(days=random.randint(1, 25))
                    due = borrow_date + timedelta(days=reader.loan_days)
                    models.BorrowRecord.objects.create(
                        reader=reader, book=book, borrow_date=borrow_date,
                        due_date=due, status=models.BorrowRecord.STATUS_BORROWING,
                        operator=op)
                    # 未归还才真正占用库存
                    book.available_copies -= 1
                    book.save(update_fields=['available_copies'])
                else:
                    borrow_date = today - timedelta(days=random.randint(20, 165))
                    due = borrow_date + timedelta(days=reader.loan_days)
                    return_date = borrow_date + timedelta(days=random.randint(5, 34))
                    record = models.BorrowRecord.objects.create(
                        reader=reader, book=book, borrow_date=borrow_date,
                        due_date=due, return_date=return_date,
                        status=models.BorrowRecord.STATUS_RETURNED,
                        operator=op)
                    record.fine = record.compute_fine()
                    record.save(update_fields=['fine'])
            self.stdout.write(f'借阅记录：{models.BorrowRecord.objects.count()} 条')

        # ---------- 任务 ----------
        if not models.ReadingTask.objects.exists():
            for title, detail, target, quota, days, start_off, end_off in TASKS:
                models.ReadingTask.objects.create(
                    title=title, detail=detail, target_count=target,
                    reward_quota=quota, reward_days=days,
                    start_date=today - timedelta(days=start_off),
                    end_date=today + timedelta(days=end_off),
                    publisher=models.User.objects.filter(username='admin').first(),
                )
            self.stdout.write(f'借阅任务：{models.ReadingTask.objects.count()} 个')

        # ---------- 公告 ----------
        if not models.Announcement.objects.exists():
            admin = models.User.objects.filter(username='admin').first()
            for title, content, scope, is_top in ANNOUNCEMENTS:
                models.Announcement.objects.create(
                    title=title, content=content, scope=scope, is_top=is_top,
                    publisher=admin)
            self.stdout.write(f'公告：{models.Announcement.objects.count()} 条')

        # ---------- 经费订单 ----------
        if not models.Order.objects.exists():
            admin = models.User.objects.filter(username='admin').first()
            lib = models.User.objects.filter(username='lib18').first()
            for idx, (title, otype, amount, status, remark) in enumerate(ORDERS, start=1):
                models.Order.objects.create(
                    oid=f'JJ{today.strftime("%Y%m%d")}{idx:04d}',
                    title=title, order_type=otype, amount=amount, status=status,
                    applicant=lib if idx != 3 else admin,
                    approver=None if status == 1 else admin,
                    remark=remark)
            self.stdout.write(f'经费订单：{models.Order.objects.count()} 条')

        # ---------- 示例资料 ----------
        if not models.LibraryFile.objects.exists():
            admin = models.User.objects.filter(username='admin').first()
            content = ('云图书馆读者手册\n\n'
                       '1. 全馆按中图法分为 22 个分区，每区设分区管理员。\n'
                       '2. 读者默认可借 5 册，借期 30 天，可续借 1 次。\n'
                       '3. 逾期每天 0.2 元，单册封顶 20 元。\n')
            f = models.LibraryFile(
                title='云图书馆读者手册', category=1, uploader=admin,
                remark='系统初始化示例文件')
            f.file.save('reader-guide.txt', ContentFile(content.encode('utf-8')),
                        save=False)
            f.size = len(content.encode('utf-8'))
            f.save()
            self.stdout.write(f'示例文件：{models.LibraryFile.objects.count()} 个')

        self.stdout.write(self.style.SUCCESS('演示数据生成完成'))
