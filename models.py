"""
游戏百科系统 - SQLAlchemy 数据库模型定义

本文件定义了所有核心实体、关联表及约束。
使用 SQLite 作为数据库，UUID 作为主键策略。
"""

import uuid
import json
from sqlalchemy import (
    Column, String, Integer, Text, DateTime, ForeignKey, Enum, Table,
    ForeignKeyConstraint, CheckConstraint, Index, create_engine, JSON
)
from sqlalchemy.orm import declarative_base, relationship, Session, sessionmaker
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.event import listens_for
from datetime import datetime
import enum
import bcrypt

# ============================================================================
# 数据库引擎初始化
# ============================================================================

# 使用 SQLite 数据库文件
DATABASE_URL = "sqlite:///./wiki_game.db"

engine = create_engine(
    DATABASE_URL,
    echo=False,  # 设为 True 可打印 SQL 日志
    connect_args={"check_same_thread": False}  # SQLite 线程安全设置
)

# ORM 基类
Base = declarative_base()

# 创建绑定到 engine 的 Session 类
# 这样 main.py 中通过 models.Session() 创建的会话可以正确访问数据库
Session = sessionmaker(bind=engine)

# ============================================================================
# 启用 SQLite 外键支持
# SQLite 默认不启用外键约束，需要通过 PRAGMA 启用
# ============================================================================

@listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """在连接数据库时启用外键约束"""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


# ============================================================================
# 枚举类型定义
# ============================================================================

class UserStatus(str, enum.Enum):
    """用户在个人库中对游戏的游玩状态"""
    WISHLIST = "想玩"
    PLAYING = "游玩中"
    COMPLETED = "已通关"
    DROPPED = "弃坑"
    SKIPPED = "跳过"


class RoleType(str, enum.Enum):
    """角色在游戏中的角色类型"""
    MAIN = "主角"
    SUPPORTING = "配角"
    ANTAGONIST = "反派"
    GAMABLE = "可攻略"
    SIDE = "支线"
    OTHER = "其他"


class Gender(str, enum.Enum):
    """性别枚举"""
    MALE = "男"
    FEMALE = "女"
    OTHER = "其他"


class Region(str, enum.Enum):
    """发售地区"""
    JP = "日本"
    CN = "中国"
    US = "美国"
    EU = "欧洲"
    WORLD = "全球"


# ============================================================================
# 关联表（多对多关系）
# ============================================================================

# Game ↔ Tag 多对多关联表
game_tags = Table(
    'game_tags',
    Base.metadata,
    Column('game_id', String(36), ForeignKey('games.id', ondelete='CASCADE'), primary_key=True),
    Column('tag_id', String(36), ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True),
    Index('idx_game_tags_game', 'game_id'),
    Index('idx_game_tags_tag', 'tag_id')
)

# Character ↔ Character 多对多关联表（社交关系）
# 注意：自引用多对多关系需要显式 ForeignKeyConstraint 来避免歧义
character_relations = Table(
    'character_relations',
    Base.metadata,
    Column('character_id', String(36), primary_key=True),
    Column('related_character_id', String(36), primary_key=True),
    Column('relation_type', String(50), nullable=False, default='朋友'),
    ForeignKeyConstraint(
        ['character_id'], ['characters.id'], ondelete='CASCADE',
        name='fk_character_relations_character'
    ),
    ForeignKeyConstraint(
        ['related_character_id'], ['characters.id'], ondelete='CASCADE',
        name='fk_character_relations_related'
    ),
    Index('idx_char_rel_char', 'character_id'),
    Index('idx_char_rel_related', 'related_character_id')
)

# Game ↔ Platform 多对多关联表（含桥接表属性）
game_platforms = Table(
    'game_platforms',
    Base.metadata,
    Column('game_id', String(36), ForeignKey('games.id', ondelete='CASCADE'), primary_key=True),
    Column('platform_id', String(36), ForeignKey('platforms.id', ondelete='CASCADE'), primary_key=True),
    Column('release_date', DateTime),  # 该平台下的发售日期
    Column('region', String(20)),      # 发售地区
    Index('idx_game_platform_game', 'game_id'),
    Index('idx_game_platform_platform', 'platform_id')
)


# ============================================================================
# 核心实体模型
# ============================================================================

def generate_uuid():
    """生成 UUID 字符串"""
    return str(uuid.uuid4())


# ============================================================================
# 密码加密（使用原生 bcrypt）
# ============================================================================

def hash_password(password: str) -> str:
    """哈希密码
    
    bcrypt 有 72 字节限制，超长密码需要截断
    """
    pwd_bytes = password.encode('utf-8')
    # bcrypt 密码不能超过 72 字节
    if len(pwd_bytes) > 72:
        pwd_bytes = pwd_bytes[:72]
    hashed = bcrypt.hashpw(pwd_bytes, bcrypt.gensalt())
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    pwd_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(pwd_bytes, hashed_bytes)


class User(Base):
    """
    用户表 - 存储玩家账号信息
    
    关键点：
    - id 使用 UUID (String(36))
    - password 存储 bcrypt 哈希值
    """
    __tablename__ = 'users'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    nickname = Column(String(100), nullable=False, unique=True)
    password = Column(String(255), nullable=False)  # 存储 bcrypt 哈希后的密码
    email = Column(String(255), nullable=False, unique=True)
    gender = Column(Enum(Gender), nullable=True)
    level = Column(Integer, default=1)  # 用户等级
    avatar = Column(String(500), nullable=True)  # 头像 URL
    description = Column(Text, nullable=True)  # 个人简介
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系：用户个人库
    library_entries = relationship("UserLibrary", back_populates="user", cascade="all, delete-orphan")

    # 关系：用户进度 - 延迟配置
    # overlaps 参数避免在 _configure_late_relationships 中重复配置时产生冲突警告
    # back_populates 指向 UserProgress.user 的 back_populates 键名
    progresses = relationship(
        "UserProgress",
        back_populates="user",
        cascade="all, delete-orphan",
        overlaps="progresses, user_progresses"
    )

    def __repr__(self):
        return f"<User(id={self.id}, nickname='{self.nickname}')>"


class Game(Base):
    """
    游戏表 - 游戏元数据核心表
    
    关键点：
    - developer_id 和 publisher_id 是外键
    - 与 Tag、Platform 通过关联表建立多对多关系
    - subtitle: 副标题
    - is_complete: 是否完结
    - dlc_count: DLC 数量
    """
    __tablename__ = 'games'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(300), nullable=False)  # 主标题
    subtitle = Column(String(300), nullable=True)  # 副标题
    description = Column(Text, nullable=True)  # 游戏简介
    release_date = Column(DateTime, nullable=True)  # 原始发售日期
    engine = Column(String(100), nullable=True)  # 游戏引擎（如 Ren'Py, Unity, Unreal 等）
    is_complete = Column(Integer, default=0)  # 是否完结 (1=是, 0=否/进行中)
    dlc_count = Column(Integer, default=0)  # DLC 数量
    developer_id = Column(String(36), ForeignKey('developers.id', ondelete='SET NULL'), nullable=True)
    publisher_id = Column(String(36), ForeignKey('publishers.id', ondelete='SET NULL'), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系：开发商、发行商
    developer = relationship("Developer", back_populates="games")
    publisher = relationship("Publisher", back_populates="games")

    # 关系：标签（多对多）
    # 注意：many-to-many 关系不能配置 delete-orphan 级联
    tags = relationship("Tag", secondary=game_tags, back_populates="games")

    # 关系：平台（通过桥接表，many-to-many）
    platforms = relationship("Platform", secondary=game_platforms, back_populates="games")

    # 关系：游戏角色关联（多对多，通过 GameCharacter 桥接表）
    # 注意：角色的归属关系现在完全通过 game_characters 表管理
    # 移除了原来的 characters 关系，因为 Character 表不再有 game_id
    game_characters = relationship("GameCharacter", back_populates="game", cascade="all, delete-orphan")

    # 关系：剧情路线
    routes = relationship("Route", back_populates="game", cascade="all, delete-orphan")

    # 关系：用户个人库
    library_entries = relationship("UserLibrary", back_populates="game", cascade="all, delete-orphan")

    # 关系：用户进度
    user_progresses = relationship("UserProgress", back_populates="game", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Game(id={self.id}, title='{self.title}')>"


class Developer(Base):
    """
    开发商表
    """
    __tablename__ = 'developers'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False, unique=True)
    country = Column(String(100), nullable=True)  # 所在国家/地区
    website = Column(String(500), nullable=True)
    founded_year = Column(Integer, nullable=True)  # 成立年份
    description = Column(Text, nullable=True)
    parent_company_id = Column(String(36), ForeignKey('developers.id', ondelete='SET NULL'), nullable=True)  # 母公司（自引用）

    # 关系：自引用（母子公司关系）
    parent_company = relationship("Developer", remote_side=[id], backref="subsidiaries")

    # 关系：该开发商开发的游戏
    games = relationship("Game", back_populates="developer")

    def __repr__(self):
        return f"<Developer(id={self.id}, name='{self.name}')>"


class Publisher(Base):
    """
    发行商表

    3NF：发行商独立，支持集团架构
    """
    __tablename__ = 'publishers'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False, unique=True)
    country = Column(String(100), nullable=True)
    website = Column(String(500), nullable=True)
    founded_year = Column(Integer, nullable=True)
    description = Column(Text, nullable=True)
    parent_company_id = Column(String(36), ForeignKey('publishers.id', ondelete='SET NULL'), nullable=True)  # 母公司名称

    # 关系：自引用（母子公司关系）
    parent_company = relationship("Publisher", remote_side=[id], backref="subsidiaries")

    # 关系：该发行商发行的游戏
    games = relationship("Game", back_populates="publisher")

    def __repr__(self):
        return f"<Publisher(id={self.id}, name='{self.name}')>"


class VoiceActor(Base):
    """
    声优表 - 存储声优/配音演员信息

    3NF：声优独立表，避免多角色重复存储
    """
    __tablename__ = 'voice_actors'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False, unique=True)  # 声优名称
    name_jp = Column(String(200), nullable=True)  # 日文原名
    gender = Column(Enum(Gender), nullable=True)  # 性别
    birthday = Column(DateTime, nullable=True)  # 生日
    birthplace = Column(String(200), nullable=True)  # 出生地
    biography = Column(Text, nullable=True)  # 简介
    website = Column(String(500), nullable=True)  # 个人网站
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系：该声优配音的角色
    characters = relationship("Character", back_populates="voice_actor")

    def __repr__(self):
        return f"<VoiceActor(id={self.id}, name='{self.name}')>"


class Tag(Base):
    """
    标签表 - 游戏标签（扁平结构，无父子关系）
    
    3NF：标签原子化，同义词/层级独立管理
    """
    __tablename__ = 'tags'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), nullable=False, unique=True)  # 标签名称，唯一
    description = Column(Text, nullable=True)  # 标签描述
    synonyms = Column(JSON, nullable=True)  # 同义词列表，如 ["AVG", "视觉小说", "Galgame"]
    usage_count = Column(Integer, default=0)  # 使用次数（用于统计热门标签）

    # 关系：游戏标签关联
    games = relationship("Game", secondary=game_tags, back_populates="tags")

    def __repr__(self):
        return f"<Tag(id={self.id}, name='{self.name}')>"

    def get_synonyms(self):
        """获取同义词列表"""
        return self.synonyms or []

    def add_synonym(self, synonym: str):
        """添加同义词"""
        if self.synonyms is None:
            self.synonyms = []
        if synonym not in self.synonyms:
            self.synonyms.append(synonym)


class Platform(Base):
    """
    平台表 - 游戏运行的硬件/软件平台
    
    1NF：平台类型与 OS 列表原子化存储
    """
    __tablename__ = 'platforms'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), nullable=False, unique=True)  # 如 "PC", "PS5", "Nintendo Switch"
    type = Column(String(50), nullable=True)  # 类型：PC / Console / Mobile / Cloud
    os_list = Column(JSON, nullable=True)  # 操作系统列表，如 ["Windows", "Linux"] 或 ["iOS", "iPadOS"]
    description = Column(Text, nullable=True)

    # 关系：游戏关联
    games = relationship("Game", secondary=game_platforms, back_populates="platforms")

    def __repr__(self):
        return f"<Platform(id={self.id}, name='{self.name}')>"

    def get_os_list(self):
        """获取操作系统列表"""
        return self.os_list or []

    def add_os(self, os_name: str):
        """添加操作系统"""
        if self.os_list is None:
            self.os_list = []
        if os_name not in self.os_list:
            self.os_list.append(os_name)


class CharacterTag(Base):
    """
    角色属性标签表 - 用于标记角色的属性标签
    
    例如：傲娇、元气、腹黑、天然呆等
    
    3NF：标签独立存储，支持分类和同义词
    """
    __tablename__ = 'character_tags'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), nullable=False, unique=True)  # 标签名称，唯一
    description = Column(Text, nullable=True)  # 标签描述
    category = Column(String(50), nullable=True)  # 标签分类：性格/外貌/身份/其他
    usage_count = Column(Integer, default=0)  # 使用次数

    def __repr__(self):
        return f"<CharacterTag(id={self.id}, name='{self.name}')>"


# Character ↔ CharacterTag 多对多关联表
character_tags = Table(
    'character_tags_relation',
    Base.metadata,
    Column('character_id', String(36), ForeignKey('characters.id', ondelete='CASCADE'), primary_key=True),
    Column('tag_id', String(36), ForeignKey('character_tags.id', ondelete='CASCADE'), primary_key=True),
    Index('idx_character_tags_char', 'character_id'),
    Index('idx_character_tags_tag', 'tag_id')
)


class Character(Base):
    """
    角色表 - 游戏内角色信息
    
    3NF：声优独立表，避免多角色重复存储
    
    核心字段：
    - name: 角色名称
    - gender: 性别
    - age_range: 年龄段
    - image: 角色图片 URL
    - voice_actor_id: 声优 ID（外键，关联 voice_actors 表，可选）
    - is_player_char: 是否玩家可操作角色
    - bio: 角色传记
    """
    __tablename__ = 'characters'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False)  # 角色名称
    gender = Column(Enum(Gender), nullable=True)  # 性别
    age_range = Column(String(50), nullable=True)  # 年龄段：少年/青年/中年/老年
    image = Column(String(500), nullable=True)  # 角色图片 URL
    voice_actor_id = Column(String(36), ForeignKey('voice_actors.id', ondelete='SET NULL'), nullable=True)  # 声优 ID（外键）
    is_player_char = Column(Integer, default=0)  # 是否玩家可操作角色 (1=是, 0=否)
    bio = Column(Text, nullable=True)  # 角色传记（替代 description）

    # 关系：声优
    # 关系：声优
    voice_actor = relationship("VoiceActor", back_populates="characters")

    # 关系：社交关系（自引用多对多）- 延迟配置
    # 注意：friends 关系在 configure_mappers 后通过事件配置
    
    # 关系：角色属性标签（多对多）
    tags = relationship("CharacterTag", secondary=character_tags, backref="characters")

    def __repr__(self):
        return f"<Character(id={self.id}, name='{self.name}')>"

    def to_dict(self, db_session=None, include_relations=False):
        """
        将角色对象转换为字典
        
        Args:
            db_session: 数据库会话（用于获取关系信息）
            include_relations: 是否包含社交关系信息
        """
        result = {
            'id': self.id,
            'name': self.name,
            'gender': self.gender.value if self.gender else None,
            'age_range': self.age_range,
            'image': self.image,
        'voice_actor_id': self.voice_actor_id,
        'is_player_char': self.is_player_char,
        'bio': self.bio
        }
        
        if include_relations and db_session:
            # 获取该角色作为发起者的关系
            outgoing = db_session.query(character_relations).filter(
                character_relations.c.character_id == self.id
            ).all()
            result['outgoing_relations'] = [
                {'related_character_id': r.related_character_id, 'relation_type': r.relation_type}
                for r in outgoing
            ]
            # 获取该角色作为接收者的关系
            incoming = db_session.query(character_relations).filter(
                character_relations.c.related_character_id == self.id
            ).all()
            result['incoming_relations'] = [
                {'character_id': r.character_id, 'relation_type': r.relation_type}
                for r in incoming
            ]
        
        return result


class Route(Base):
    """
    剧情路线表 - 支持继承/衍生体系（通过 parent_route_id 自引用）
    
    3NF：路线归属游戏，层级通过自引用实现
    
    例如：
    - 主线路线 (根)
      - 真结局路线 (衍生)
      - 普通结局路线 (衍生)
    
    核心字段：
    - game_id: 所属游戏
    - name: 路线名称
    - is_hidden: 是否隐藏路线
    - parent_route_id: 父路线 ID（自引用）
    - character_id: 关联角色（可选，为某个角色专属路线）
    """
    __tablename__ = 'routes'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False)  # 路线名称
    description = Column(Text, nullable=True)  # 路线描述
    is_hidden = Column(Integer, default=0)  # 是否隐藏路线 (1=是, 0=否)
    is_main_route = Column(Integer, default=0)  # 是否路线Tag/主路线 (1=是, 0=否)，用于画树形结构
    is_active = Column(Integer, default=1)  # 是否激活 (1=是, 0=否)
    game_id = Column(String(36), ForeignKey('games.id', ondelete='CASCADE'), nullable=True)  # 所属游戏
    parent_route_id = Column(String(36), ForeignKey('routes.id', ondelete='SET NULL'), nullable=True)  # 父路线 ID（自引用）
    character_id = Column(String(36), ForeignKey('characters.id', ondelete='SET NULL'), nullable=True)  # 关联角色（可选）

    # 关系：所属游戏
    game = relationship("Game", back_populates="routes")

    # 关系：自引用（路线继承）
    parent_route = relationship("Route", remote_side=[id], backref="derived_routes")

    # 关系：关联角色
    character = relationship("Character", foreign_keys=[character_id])

    # 关系：结局
    endings = relationship("Ending", back_populates="route", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Route(id={self.id}, name='{self.name}')>"


class Ending(Base):
    """
    结局表 - 记录游戏的多个结局
    
    3NF：结局依赖路线，要求独立存储
    
    核心字段：
    - route_id: 所属路线
    - name: 结局名称
    - ending_type: 结局类型（true ending / HE / BE 等）
    - requirements: 触发条件（JSON 格式）
    """
    __tablename__ = 'endings'

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False)  # 结局名称
    ending_type = Column(String(50), nullable=False)  # 结局类型：true ending / HE / BE / TE 等
    requirements = Column(JSON, nullable=True)  # 触发条件（JSON 格式），如 {"type": "choice", "conditions": [{"flag": "x", "value": true}]}
    description = Column(Text, nullable=True)  # 结局内容描述
    route_id = Column(String(36), ForeignKey('routes.id', ondelete='CASCADE'), nullable=True)

    # 关系：所属路线
    route = relationship("Route", back_populates="endings")

    def __repr__(self):
        return f"<Ending(id={self.id}, name='{self.name}', type='{self.ending_type}')>"

    def get_requirements(self):
        """获取触发条件"""
        return self.requirements or {}


class UserLibrary(Base):
    """
    用户游戏库表 - 桥接表（User ↔ Game 多对多）+ 用户个性化数据
    
    3NF：用户-游戏多对多，状态独立
    
    关键点：
    - 复合主键：(user_id, game_id)
    - Check 约束：rating 必须在 1-5 之间
    - status 使用 ENUM 限制取值
    """
    __tablename__ = 'user_library'

    user_id = Column(String(36), ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    game_id = Column(String(36), ForeignKey('games.id', ondelete='CASCADE'), primary_key=True)

    # 游玩状态 - 默认为"想玩"
    status = Column(Enum(UserStatus), default=UserStatus.WISHLIST, nullable=False)

    # 评分 - Check 约束限制 1-5 星
    rating = Column(Integer, nullable=True)

    # 评测内容
    review = Column(Text, nullable=True)

    # 时间戳
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系：用户和游戏
    user = relationship("User", back_populates="library_entries")
    game = relationship("Game", back_populates="library_entries")

    # 添加 Check 约束：rating 必须在 1-5 之间
    __mapper_args__ = {}

    # 为 UserLibrary 添加 Check 约束（SQLite 需要在创建表时指定）
    __table_args__ = (
        CheckConstraint('rating >= 1 AND rating <= 5', name='check_rating_range'),
    )

    def __repr__(self):
        return f"<UserLibrary(user_id={self.user_id}, game_id={self.game_id}, status='{self.status}', rating={self.rating})>"


# ============================================================================
# GameCharacter 关联模型（游戏与角色的多对多关系）
# ============================================================================

class GameCharacter(Base):
    """
    游戏角色关联表 - 桥接表（Game ↔ Character 多对多）
    
    2NF：复合主键，所有字段完全依赖 (game_id, character_id) 逻辑键
    
    核心字段：
    - game_id: 游戏 ID
    - character_id: 角色 ID
    - role_type: 角色类型（主角/配角/反派/可攻略等）
    - is_main: 是否主要角色
    - unlock_condition: 解锁条件（JSONB）
    - appearance: 出场章节/场景描述
    """
    __tablename__ = 'game_characters'

    game_id = Column(String(36), ForeignKey('games.id', ondelete='CASCADE'), primary_key=True)
    character_id = Column(String(36), ForeignKey('characters.id', ondelete='CASCADE'), primary_key=True)
    role_type = Column(String(50), nullable=False, default='OTHER')  # 主角/配角/反派/可攻略等
    is_main = Column(Integer, default=0)  # 是否主要角色 (1=是, 0=否)
    unlock_condition = Column(JSON, nullable=True)  # 解锁条件，如 {"type": "default", "requirements": []}
    appearance = Column(Text, nullable=True)  # 出场章节/场景描述

    # 关系：游戏 - 延迟配置
    game = relationship("Game", back_populates="game_characters")

    # 关系：角色 - 延迟配置（在 configure_mappers 后设置 back_populates）
    character = relationship("Character")

    __table_args__ = (
        Index('idx_game_characters_game', 'game_id'),
        Index('idx_game_characters_char', 'character_id'),
    )

    def __repr__(self):
        return f"<GameCharacter(game_id={self.game_id}, character_id={self.character_id}, role_type='{self.role_type}')>"

    def get_unlock_condition(self):
        """获取解锁条件"""
        return self.unlock_condition or {}


# ============================================================================
# UserProgress 模型（用户游戏进度）
# ============================================================================

class UserProgress(Base):
    """
    用户游戏进度表
    
    2NF：进度属性完全依赖 (user_id, game_id) 逻辑键
    
    核心字段：
    - user_id: 用户 ID
    - game_id: 游戏 ID
    - current_route_id: 当前路线 ID
    - unlocked_tags: 已解锁标签（JSONB）
    - last_updated: 最后更新时间
    """
    __tablename__ = 'user_progress'

    id = Column(Integer, primary_key=True, autoincrement=True)  # surrogate主键
    user_id = Column(String(36), ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    game_id = Column(String(36), ForeignKey('games.id', ondelete='CASCADE'), nullable=False)
    current_route_id = Column(String(36), ForeignKey('routes.id', ondelete='SET NULL'), nullable=True)
    unlocked_tags = Column(JSON, nullable=True)  # 已解锁标签列表，如 ["tag1", "tag2"]
    progress_data = Column(JSON, nullable=True)  # 进度数据，如 {"completed_chapters": [1, 2, 3], "choices": {...}}
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 复合唯一索引
    __table_args__ = (
        Index('idx_user_progress_unique', 'user_id', 'game_id', unique=True),
    )

    # 关系：用户
    # User.progresses (back_populates="user") 和 UserProgress.user (back_populates="progresses")
    # 通过 back_populates 互相链接，overlaps 用于消除关系冲突警告
    user = relationship("User", back_populates="progresses", overlaps="progresses, user_progresses")

    # 关系：游戏
    game = relationship("Game", back_populates="user_progresses")

    # 关系：当前路线
    current_route = relationship("Route", foreign_keys=[current_route_id])

    def __repr__(self):
        return f"<UserProgress(id={self.id}, user_id={self.user_id}, game_id={self.game_id})>"

    def get_unlocked_tags(self):
        """获取已解锁标签列表"""
        return self.unlocked_tags or []

    def add_unlocked_tag(self, tag_id: str):
        """添加已解锁标签"""
        if self.unlocked_tags is None:
            self.unlocked_tags = []
        if tag_id not in self.unlocked_tags:
            self.unlocked_tags.append(tag_id)

    def get_progress_data(self):
        """获取进度数据"""
        return self.progress_data or {}


# ============================================================================
# 数据库初始化
# ============================================================================

def ensure_default_admin():
    """
    确保默认管理员账户存在
    用户名和密码都为 admin
    """
    session = Session()
    try:
        # 查找是否已有管理员账户
        admin_user = session.query(User).filter(User.nickname == "admin").first()
        
        if not admin_user:
            # 创建默认管理员账户
            admin_user = User(
                nickname="admin",
                email="admin@gamewiki.com",
                password=hash_password("admin"),  # 密码为 admin
                level=100  # 管理员等级
            )
            session.add(admin_user)
            session.commit()
            print("默认管理员账户已创建 (用户名: admin, 密码: admin)")
        else:
            print("默认管理员账户已存在")
    except Exception as e:
        session.rollback()
        print(f"创建默认管理员账户失败: {e}")
    finally:
        session.close()


def init_db():
    """
    初始化数据库 - 创建所有表并确保默认管理员账户存在
    注意：SQLite 的 Check 约束在 3.35.0 版本后才被强制执行
    SQLAlchemy 会在创建表时自动添加 Check 约束
    """
    # 确保所有 mapper 配置完成
    from sqlalchemy.orm import configure_mappers
    configure_mappers()
    
    # 在 configure_mappers 后配置延迟关系
    _configure_late_relationships()

    Base.metadata.create_all(engine)
    print("数据库初始化完成！")
    
    # 确保默认管理员账户存在
    ensure_default_admin()
    
    return engine


def _configure_late_relationships():
    """配置需要延迟配置的关系（避免循环依赖）"""
    # User <-> UserProgress 双向关系已在类定义中通过 back_populates 正确配置
    # User.progresses (back_populates="user") <-> UserProgress.user (back_populates="progresses")
    # overlaps 参数用于消除 SQLAlchemy 的关系冲突警告
    
    # Character.game_characters 和 GameCharacter.character 双向关系
    Character.game_characters = relationship(
        "GameCharacter",
        back_populates="character",
        cascade="all, delete-orphan"
    )
    
    # 更新 GameCharacter.character 的 back_populates
    GameCharacter.character = relationship(
        "Character",
        back_populates="game_characters"
    )
    
    # Character.friends (多对多自引用关系)
    Character.friends = relationship(
        "Character",
        secondary=character_relations,
        primaryjoin="Character.id == character_relations.c.character_id",
        secondaryjoin="Character.id == character_relations.c.related_character_id",
        foreign_keys=[
            character_relations.c.character_id,
            character_relations.c.related_character_id
        ],
        backref="related_by"
    )
    
    # Character.tags 已经在类定义中配置


# 如果直接运行此文件，则初始化数据库
if __name__ == "__main__":
    init_db()
    print("数据库文件: wiki_game.db")