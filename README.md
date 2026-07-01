# 游戏百科系统 (Game Wiki System)

一个基于 FastAPI + SQLite 的游戏百科与玩家进度管理系统，支持各类游戏的详细数据管理。

## 功能特性

- 🎮 **游戏管理** - 游戏的 CRUD 操作，支持标签、平台、开发商、发行商关联
- 👤 **用户系统** - 用户注册、登录、JWT 认证
- 📚 **个人游戏库** - 玩家可以将游戏加入个人库，设置游玩状态和评分
- 📊 **进度追踪** - 记录用户在游戏中的进度和解锁状态
- 🎭 **角色管理** - 游戏角色信息、声优、社交关系、属性标签
- 📖 **剧情路线** - 支持树形结构的剧情路线和结局管理
- 🏷️ **标签系统** - 游戏标签和角色标签分类管理
- 👨‍💼 **管理员权限** - 内置管理员角色和后台管理 API

## 技术栈

| 组件 | 技术 |
|------|------|
| Web 框架 | FastAPI |
| 数据库 ORM | SQLAlchemy 2.0+ |
| 数据库 | SQLite |
| 认证 | JWT (python-jose) |
| 密码哈希 | bcrypt |
| 数据验证 | Pydantic v2 |

## 项目结构

```
.
├── main.py                  # FastAPI 应用入口
├── models.py                # SQLAlchemy 数据库模型
├── functions.py             # 数据库操作函数
├── requirements.txt         # Python 依赖
├── api/
│   ├── routes/              # API 路由
│   │   ├── auth_routes.py   # 认证路由（注册/登录）
│   │   ├── game_routes.py   # 游戏管理路由
│   │   ├── library_routes.py# 个人库路由
│   │   ├── character_routes.py # 角色管理路由
│   │   ├── seed_routes.py   # 种子数据路由
│   │   └── admin_routes.py  # 管理员路由
│   └── schemas/             # Pydantic 模式定义
├── services/                # 业务逻辑服务
│   ├── auth_service.py      # 认证服务
│   └── response_service.py  # 响应格式化服务
└── templates/               # 静态模板目录
```

## 快速开始

### 环境要求

- Python 3.9+
- pip

### 安装

```bash
# 克隆项目
git clone https://github.com/CarrotFish/Game-Wiki-Database
cd Game-Wiki-Database

# 安装依赖
pip install -r requirements.txt
```

### 运行

```bash
# 启动开发服务器
python main.py
```

服务将在 `http://0.0.0.0:8000` 启动。

通过浏览器打开 `http://127.0.0.1:8000` 访问Wiki。

通过浏览器打开 `http://127.0.0.1:8000/admin.html` 修改数据库数据。

## API 接口

### 认证接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/register` | 用户注册 |
| POST | `/api/auth/login` | 用户登录 |
| GET | `/api/auth/me` | 获取当前用户信息 |

### 游戏接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/games` | 获取游戏列表 |
| POST | `/api/games` | 创建游戏 |
| GET | `/api/games/{id}` | 获取游戏详情 |
| PUT | `/api/games/{id}` | 更新游戏 |
| DELETE | `/api/games/{id}` | 删除游戏 |

### 个人库接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/library` | 获取个人库列表 |
| POST | `/api/library` | 添加游戏到个人库 |
| PUT | `/api/library/{game_id}` | 更新游戏状态 |
| DELETE | `/api/library/{game_id}` | 从个人库移除游戏 |

### 角色接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/characters` | 获取角色列表 |
| POST | `/api/characters` | 创建角色 |
| GET | `/api/characters/{id}` | 获取角色详情 |

### 管理员接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/admin/users` | 获取用户列表 |
| PUT | `/api/admin/users/{id}` | 更新用户 |
| DELETE | `/api/admin/users/{id}` | 删除用户 |

## 数据库模型

### 核心实体

- **User** - 用户账户
- **Game** - 游戏元数据
- **Developer** - 开发商
- **Publisher** - 发行商
- **Platform** - 运行平台
- **Character** - 游戏角色
- **VoiceActor** - 声优
- **Tag** - 游戏标签
- **CharacterTag** - 角色标签
- **Route** - 剧情路线
- **Ending** - 结局
- **UserLibrary** - 用户个人库
- **UserProgress** - 用户游戏进度

### 默认管理员账号

系统启动时会自动创建默认管理员账号：
- 用户名: `admin`
- 密码: `admin`
