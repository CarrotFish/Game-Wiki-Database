"""
Pydantic 数据模型（用于请求/响应）
"""

from pydantic import BaseModel, Field
from typing import Optional, List


# ============================================================================
# 用户相关
# ============================================================================

class UserCreate(BaseModel):
    """创建用户请求体"""
    nickname: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=6)
    email: str = Field(..., max_length=255)
    gender: Optional[str] = None
    description: Optional[str] = None


class LoginResponse(BaseModel):
    """登录响应体"""
    access_token: str
    token_type: str
    user: "UserResponse"


class UserLogin(BaseModel):
    """用户登录请求体"""
    email: str = Field(..., description="用户邮箱")
    password: str = Field(..., description="用户密码")


class UserResponse(BaseModel):
    """用户响应体"""
    id: str
    nickname: str
    email: str
    gender: Optional[str] = None
    level: int
    avatar: Optional[str] = None
    description: Optional[str] = None
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 游戏相关
# ============================================================================

class GameCreate(BaseModel):
    """创建游戏请求体"""
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None
    release_date: Optional[str] = None
    engine: Optional[str] = None
    developer_id: Optional[str] = None
    publisher_id: Optional[str] = None


class GameResponse(BaseModel):
    """游戏响应体"""
    id: str
    title: str
    description: Optional[str] = None
    release_date: Optional[str] = None
    engine: Optional[str] = None
    developer_id: Optional[str] = None
    publisher_id: Optional[str] = None
    tags: List[dict] = []
    platforms: List[dict] = []

    class Config:
        from_attributes = True


# ============================================================================
# 标签相关
# ============================================================================

class TagCreate(BaseModel):
    """创建标签请求体"""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class TagResponse(BaseModel):
    """标签响应体"""
    id: str
    name: str
    description: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 用户游戏库相关
# ============================================================================

class LibraryEntryCreate(BaseModel):
    """添加游戏到用户库请求体"""
    user_id: str
    game_id: str
    status: Optional[str] = "想玩"
    rating: Optional[int] = None
    review: Optional[str] = None


class LibraryEntryResponse(BaseModel):
    """用户游戏库条目响应体"""
    user_id: str
    game_id: str
    status: str
    rating: Optional[int] = None
    review: Optional[str] = None
    last_updated: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 开发商/发行商相关
# ============================================================================

class DeveloperCreate(BaseModel):
    name: str
    country: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None


class DeveloperResponse(BaseModel):
    id: str
    name: str
    country: Optional[str] = None
    website: Optional[str] = None

    class Config:
        from_attributes = True


class PublisherCreate(BaseModel):
    name: str
    country: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None


class PublisherResponse(BaseModel):
    id: str
    name: str
    country: Optional[str] = None
    website: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 平台相关
# ============================================================================

class PlatformCreate(BaseModel):
    name: str
    ptype: Optional[str] = None
    description: Optional[str] = None


class PlatformResponse(BaseModel):
    id: str
    name: str
    ptype: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 角色相关
# ============================================================================

class CharacterCreate(BaseModel):
    """创建角色请求体 - 角色和游戏的多对多关系通过 GameCharacter 表管理"""
    name: str
    name_jp: Optional[str] = None
    age_range: Optional[str] = None
    gender: Optional[str] = None
    voice_actor: Optional[str] = None
    is_player_char: int = 0
    description: Optional[str] = None
    game_ids: Optional[List[str]] = None  # 关联的游戏 ID 列表


class CharacterResponse(BaseModel):
    """角色响应体 - 角色和游戏的多对多关系通过 GameCharacter 表管理"""
    id: str
    name: str
    name_jp: Optional[str] = None
    age_range: Optional[str] = None
    gender: Optional[str] = None
    voice_actor: Optional[str] = None
    is_player_char: int
    description: Optional[str] = None
    associated_games: List[dict] = []  # 关联的游戏列表

    class Config:
        from_attributes = True


# ============================================================================
# 声优相关
# ============================================================================

class VoiceActorCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    name_jp: Optional[str] = None
    gender: Optional[str] = None
    birthday: Optional[str] = None
    birthplace: Optional[str] = None
    biography: Optional[str] = None
    website: Optional[str] = None


class VoiceActorResponse(BaseModel):
    id: str
    name: str
    name_jp: Optional[str] = None
    gender: Optional[str] = None
    birthday: Optional[str] = None
    birthplace: Optional[str] = None
    biography: Optional[str] = None
    website: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 剧情路线相关
# ============================================================================

class RouteCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    is_hidden: int = 0
    game_id: str
    parent_route_id: Optional[str] = None
    character_id: Optional[str] = None


class RouteResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    is_hidden: int
    game_id: str
    parent_route_id: Optional[str] = None
    character_id: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 结局相关
# ============================================================================

class EndingCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    ending_type: str = Field(..., min_length=1, max_length=50)
    requirements: Optional[dict] = None
    description: Optional[str] = None
    route_id: str


class EndingResponse(BaseModel):
    id: str
    name: str
    ending_type: str
    requirements: Optional[dict] = None
    description: Optional[str] = None
    route_id: str

    class Config:
        from_attributes = True


# ============================================================================
# 游戏角色关联相关
# ============================================================================

class GameCharacterCreate(BaseModel):
    game_id: str
    character_id: str
    role_type: str = Field(default="OTHER", description="主角/配角/反派/可攻略等")
    is_main: int = 0
    unlock_condition: Optional[dict] = None
    appearance: Optional[str] = None


class GameCharacterResponse(BaseModel):
    game_id: str
    character_id: str
    role_type: str
    is_main: int
    unlock_condition: Optional[dict] = None
    appearance: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 用户进度相关
# ============================================================================

class UserProgressCreate(BaseModel):
    user_id: str
    game_id: str
    current_route_id: Optional[str] = None
    unlocked_tags: Optional[list] = None
    progress_data: Optional[dict] = None


class UserProgressResponse(BaseModel):
    id: int
    user_id: str
    game_id: str
    current_route_id: Optional[str] = None
    unlocked_tags: Optional[list] = None
    progress_data: Optional[dict] = None
    last_updated: Optional[str] = None

    class Config:
        from_attributes = True


# ============================================================================
# 角色关系相关
# ============================================================================

class CharacterRelationCreate(BaseModel):
    """创建角色关系请求体"""
    character_id: str
    related_character_id: str
    relation_type: str = Field(..., min_length=1, description="关系类型：朋友/敌人/亲人/恋人/师徒 等")


class CharacterRelationUpdate(BaseModel):
    """更新角色关系请求体"""
    relation_type: str = Field(..., min_length=1, description="关系类型：朋友/敌人/亲人/恋人/师徒 等")


class CharacterRelationResponse(BaseModel):
    """角色关系响应体"""
    character_id: str
    related_character_id: str
    relation_type: str

    class Config:
        from_attributes = True


class CharacterDetailResponse(BaseModel):
    """角色详情响应体（包含关系信息）- 角色和游戏的多对多关系通过 GameCharacter 表管理"""
    id: str
    name: str
    name_jp: Optional[str] = None
    age_range: Optional[str] = None
    gender: Optional[str] = None
    voice_actor_id: Optional[str] = None
    voice_actor: Optional[str] = None
    is_player_char: int
    role_type: Optional[str] = None
    description: Optional[str] = None
    associated_games: List[dict] = []  # 关联的游戏列表
    outgoing_relations: List[dict] = []
    incoming_relations: List[dict] = []
    tags: List[dict] = []  # 角色属性标签

    class Config:
        from_attributes = True


# ============================================================================
# 剧情路线树相关
# ============================================================================

class RouteTreeNode(BaseModel):
    """剧情路线树节点"""
    id: str
    name: str
    description: Optional[str] = None
    game_id: str
    parent_route_id: Optional[str] = None
    children: List["RouteTreeNode"] = []
    endings: List[dict] = []

    class Config:
        from_attributes = True
