# 云图书馆 · 大学图书馆管理系统

一个基于 **Django 5.2** 的大学图书馆管理系统，参照课程《企业员工管理系统》的技术路线独立实现，界面与业务全部重做。

## 核心特色

- **22 个图书分区**：严格按《中图法》22 个基本大类划分，每个分区绑定一名普通管理员，可独立入库、办理借还。
- **馆长唯一超级管理员**：全馆只有 `admin` 一个馆长，其余 22 名分区管理员各自只管理本分区，数据范围由 RBAC 自动收窄。
- **借阅业务闭环**：库存随借出/归还自动增减；应还日期按读者个人借期计算；逾期天数、罚金实时推导，无需定时任务。
- **任务奖励闭环**：管理员发布借阅任务 → 系统按任务周期内的借阅数量自动统计进度 → 读者领取奖励后，**可借册数与借期真实写入用户额度**。
- **AI 馆员助手**：双引擎设计。配置了大模型 Key 时结合真实馆藏与规则作答；无 Key 或网络失败时自动降级为本地数据库问答引擎，离线也能回答"哪些书能借、能借多久、我还欠几本"。
- **左侧导航 + 自研 CSS**：不依赖 Bootstrap 或老师提供的样式，全站手写一套设计系统（深墨绿侧栏 + 铜金点缀），含响应式抽屉导航。

## 功能清单

| 模块 | 说明 |
| --- | --- |
| 工作台 | 馆藏/在借/逾期/读者统计、最新公告、借阅热门、分区藏书条、我的在借 |
| 图书管理 | 检索（书名/作者/ISBN/出版社）、分区筛选、入库、编辑、下架、详情与借阅历史 |
| 22 个分区 | 分区藏书与借阅量、管理员展示；馆长可在线指派/取消分区管理员 |
| 借阅管理 | 办理借出（校验额度、库存、重复借阅、逾期停借）、归还、续借、状态筛选 |
| 我的借阅 | 读者自助查看在借、应还、罚金与历史记录，可自助续借 |
| 公告系统 | 全馆公告 / 仅管理人员公告，置顶、编辑、删除 |
| 任务管理 | 发布借阅任务、进度条、达标领取奖励、管理员查看参与情况 |
| 角色管理 | RBAC 权限矩阵，**仅管理人员可见**；馆长可维护角色权限 |
| 用户管理 | 账号、角色、城市、额度、启停用、重置密码（馆长专属） |
| 数据统计 | 分区藏书、近 6 月借还趋势、借阅 Top10、状态构成、读者地域（ECharts） |
| 经费订单 | 维修/采购/活动经费申请，馆长审批 → 支付/驳回 |
| 文件上传 | 规章制度、清单、培训资料，普通管理员与馆长可用 |
| 城市列表 | 22 个城市，展示读者来自哪里，可按城市统计人数 |
| AI 助手 | 独立工作台 + 全站悬浮聊天窗 |

## 技术栈

- Python 3.11 / Django 5.2
- SQLite（默认，零配置）；支持一键切换 MySQL
- Pillow（图形验证码、封面图）
- ECharts 5（本地文件，无需联网）
- 纯手写 CSS（`app01/static/css/lms.css`）+ 原生 JavaScript

## 快速开始

```powershell
# 1. 进入项目
cd P:\hua0321\图书管理系统

# 2. 首次：创建项目内虚拟环境并安装依赖（已部署可跳过）
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. 初始化数据库（首次；仓库自带的 db.sqlite3 已含演示数据，可跳过）
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py init_data      # 权限、角色、22 分区、城市、知识库、账号
.\.venv\Scripts\python.exe manage.py demo_data      # 88 种图书 + 58 条借阅 + 任务/公告/经费

# 4. 启动（或直接双击 _run.ps1）
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

或直接双击运行 `_run.ps1`。

打开 <http://127.0.0.1:8001/login/>

### 演示账号

| 身份 | 账号 | 密码 | 说明 |
| --- | --- | --- | --- |
| 馆长（唯一超级管理员） | `admin` | `admin123` | 全馆数据、审批经费、指派分区管理员 |
| 分区管理员 | `lib01` ~ `lib22` | `123456` | 编号对应第 N 个分区，只能管理本区 |
| 读者 | `reader01` ~ `reader05` | `123456` | 浏览、任务、AI、我的借阅 |

> 想体验分区管理员的"数据隔离"，用 `lib09` 登录后看图书列表，只会出现 09 文学分区的书。

## 目录结构

```
图书管理系统/
├─ manage.py
├─ selftest.py                 # 三角色全页面自测脚本
├─ _run.ps1                    # 一键启动
├─ requirements.txt
├─ lms/                        # 项目配置
│  ├─ settings.py
│  └─ urls.py
├─ app01/
│  ├─ models.py                # 11 张业务表 + 借阅/罚金/任务推导逻辑
│  ├─ forms.py                 # 表单校验（库存、额度、重复借阅、金额）
│  ├─ urls.py
│  ├─ views/                   # 按模块拆分：book/borrow/task/order/user/ai...
│  ├─ utils/
│  │  ├─ rbac.py               # 数据范围：全馆 / 本分区 / 本人
│  │  ├─ pagination.py         # 通用分页（自研样式）
│  │  ├─ captcha.py            # 图形验证码
│  │  └─ ai.py                 # AI 双引擎（大模型 + 本地规则）
│  ├─ middleware/auth.py       # 登录拦截 + 接口权限装饰器
│  ├─ context_processors.py    # 左侧导航全局数据
│  ├─ templatetags/lms_tags.py # 权限/徽章/金额过滤器
│  ├─ management/commands/     # init_data / demo_data
│  ├─ static/css/lms.css       # 全站自研设计系统
│  └─ templates/               # 26 个页面模板（共用 layout.html）
└─ media/                      # 封面、头像、上传文件
```

## 权限设计（RBAC）

`角色 → 权限点 → 菜单可见性 + 数据范围`

- 32 个权限点，按「基础 / 馆藏 / 流通 / 公告 / 任务 / 经费 / 资料 / 统计 / 系统」分组。
- 3 个内置角色：馆长（`super`，32 项）、分区管理员（`librarian`，26 项）、读者（`reader`，8 项）。
- 菜单由 `{{ request.user|has_perm:'book_add' }}` 控制，后端再用 `@require_permission` 二次校验，避免"隐藏按钮即安全"的漏洞。
- 数据范围在 `utils/rbac.py` 统一收口：馆长全馆、分区管理员本区、读者仅本人。

## 业务规则

| 规则 | 取值 |
| --- | --- |
| 读者默认可借 | 5 册（`User.quota_limit`） |
| 读者默认借期 | 30 天（`User.loan_days`） |
| 续借 | 每册 1 次，顺延一个借期；逾期不可续借 |
| 逾期罚金 | 0.2 元/天，单册封顶 20 元 |
| 逾期限制 | 有逾期未还图书时暂停借阅 |
| 任务奖励 | 可借册数 +N、借期 +N 天，领取时写入用户额度 |

## 切换 MySQL（可选）

```powershell
$env:DB_ENGINE = 'mysql'
$env:DB_NAME = 'lms'
$env:DB_USER = 'root'
$env:DB_PASSWORD = '你的密码'
& $py manage.py migrate
```

## AI 助手配置（可选）

未配置也能用（本地引擎）。若要接大模型：

```powershell
setx AI_API_KEY "你的Key"
setx AI_BASE_URL "https://api.siliconflow.cn/v1"
setx AI_MODEL "Qwen/Qwen2.5-7B-Instruct"
```

Key 只从环境变量读取，不写入代码与仓库。

## 自测

```powershell
& $py selftest.py
```

会以馆长、分区管理员、读者三种身份遍历 29 个页面与 4 个 AI 问答，全部返回 200 即通过。
