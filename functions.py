"""
游戏百科系统 - 数据库操作函数

本文件包含所有数据库 CRUD 操作函数，从 main.py 中独立出来。
"""

from sqlalchemy.orm import Session
from sqlalchemy import select, text
from typing import List, Optional
from datetime import datetime
import json
import models
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from services.auth_service import decode_access_token, UserLevel

# OAuth2 令牌获取器
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ============================================================================
# 用户相关操作
# ============================================================================

def create_user(
    db: Session,
    nickname: str,
    password: str,
    email: str,
    gender: Optional[str] = None,
    description: Optional[str] = None,
    level: int = 1,
    avatar: Optional[str] = None
) -> models.User:
    """创建新用户"""
    user = models.User(
        nickname=nickname,
        password=models.hash_password(password),
        email=email,
        gender=gender,
        description=description,
        level=level,
        avatar=avatar
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user_by_id(db: Session, user_id: str) -> Optional[models.User]:
    """根据 ID 获取用户"""
    return db.query(models.User).filter(models.User.id == user_id).first()


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    """根据邮箱获取用户"""
    return db.query(models.User).filter(models.User.email == email).first()


def get_user_by_nickname(db: Session, nickname: str) -> Optional[models.User]:
    """根据昵称获取用户"""
    return db.query(models.User).filter(models.User.nickname == nickname).first()


def verify_user_login(db: Session, username: str, password: str) -> Optional[models.User]:
    """验证用户登录（支持邮箱或昵称登录）"""
    user = db.query(models.User).filter(models.User.email == username).first()
    if not user:
        user = db.query(models.User).filter(models.User.nickname == username).first()
    if user and models.verify_password(password, user.password):
        return user
    return None


def list_users(db: Session, page: int = 1, size: int = 20) -> List[models.User]:
    """获取用户列表（分页）"""
    return db.query(models.User).offset((page - 1) * size).limit(size).all()


def update_user(db: Session, user: models.User, **kwargs) -> models.User:
    """更新用户信息"""
    for key, value in kwargs.items():
        if hasattr(user, key) and value is not None:
            setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: str) -> bool:
    """删除用户"""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user:
        db.delete(user)
        db.commit()
        return True
    return False


# ============================================================================
# 游戏相关操作
# ============================================================================

def create_game(
    db: Session,
    title: str,
    description: Optional[str] = None,
    release_date: Optional[str] = None,
    engine: Optional[str] = None,
    developer_id: Optional[str] = None,
    publisher_id: Optional[str] = None,
    subtitle: Optional[str] = None,
    is_complete: int = 0,
    dlc_count: int = 0
) -> models.Game:
    """创建新游戏"""
    game = models.Game(
        title=title,
        description=description,
        subtitle=subtitle,
        engine=engine,
        is_complete=is_complete,
        dlc_count=dlc_count,
        developer_id=developer_id,
        publisher_id=publisher_id
    )
    
    if release_date:
        try:
            game.release_date = datetime.fromisoformat(release_date.replace('Z', '+00:00'))
        except ValueError:
            game.release_date = datetime.strptime(release_date, "%Y-%m-%d")
    
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def get_game_by_id(db: Session, game_id: str) -> Optional[models.Game]:
    """根据 ID 获取游戏"""
    return db.query(models.Game).filter(models.Game.id == game_id).first()


def list_games(
    db: Session,
    page: int = 1,
    size: int = 20,
    tag: Optional[str] = None,
    developer: Optional[str] = None,
    platform: Optional[str] = None
) -> List[models.Game]:
    """获取游戏列表（支持分页和过滤）"""
    query = db.query(models.Game)
    
    if tag:
        query = query.join(models.Game.tags).filter(models.Tag.name == tag)
    
    if developer:
        query = query.filter(models.Game.developer.has(models.Developer.name == developer))
    
    if platform:
        query = query.join(models.Game.platforms).filter(models.Platform.name == platform)
    
    return query.offset((page - 1) * size).limit(size).all()


def update_game(db: Session, game: models.Game, **kwargs) -> models.Game:
    """更新游戏信息"""
    for key, value in kwargs.items():
        if hasattr(game, key) and value is not None:
            if key == 'release_date' and isinstance(value, str):
                try:
                    setattr(game, key, datetime.fromisoformat(value.replace('Z', '+00:00')))
                except ValueError:
                    setattr(game, key, datetime.strptime(value, "%Y-%m-%d"))
            else:
                setattr(game, key, value)
    db.commit()
    db.refresh(game)
    return game


def delete_game(db: Session, game_id: str) -> bool:
    """删除游戏"""
    game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if game:
        db.delete(game)
        db.commit()
        return True
    return False


# ============================================================================
# 标签相关操作
# ============================================================================

def create_tag(
    db: Session,
    name: str,
    description: Optional[str] = None,
    synonyms: Optional[list] = None,
    usage_count: int = 0
) -> models.Tag:
    """创建新标签"""
    tag = models.Tag(
        name=name,
        description=description,
        synonyms=synonyms,
        usage_count=usage_count
    )
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def get_tag_by_id(db: Session, tag_id: str) -> Optional[models.Tag]:
    """根据 ID 获取标签"""
    return db.query(models.Tag).filter(models.Tag.id == tag_id).first()


def get_tag_by_name(db: Session, name: str) -> Optional[models.Tag]:
    """根据名称获取标签"""
    return db.query(models.Tag).filter(models.Tag.name == name).first()


def list_tags(db: Session) -> List[models.Tag]:
    """获取所有标签"""
    return db.query(models.Tag).all()


def delete_tag(db: Session, tag_id: str) -> bool:
    """删除标签"""
    tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if tag:
        db.delete(tag)
        db.commit()
        return True
    return False


# ============================================================================
# 开发商相关操作
# ============================================================================

def create_developer(
    db: Session,
    name: str,
    country: Optional[str] = None,
    website: Optional[str] = None,
    description: Optional[str] = None,
    founded_year: Optional[int] = None,
    parent_company_id: Optional[str] = None
) -> models.Developer:
    """创建开发商"""
    developer = models.Developer(
        name=name,
        country=country,
        website=website,
        description=description,
        founded_year=founded_year,
        parent_company_id=parent_company_id
    )
    db.add(developer)
    db.commit()
    db.refresh(developer)
    return developer


def get_developer_by_id(db: Session, developer_id: str) -> Optional[models.Developer]:
    """根据 ID 获取开发商"""
    return db.query(models.Developer).filter(models.Developer.id == developer_id).first()


def update_developer(db: Session, developer: models.Developer, **kwargs) -> models.Developer:
    """更新开发商信息"""
    for key, value in kwargs.items():
        if hasattr(developer, key) and value is not None:
            setattr(developer, key, value)
    db.commit()
    db.refresh(developer)
    return developer


def list_developers(db: Session) -> List[models.Developer]:
    """获取开发商列表"""
    return db.query(models.Developer).all()


# ============================================================================
# 发行商相关操作
# ============================================================================

def create_publisher(
    db: Session,
    name: str,
    country: Optional[str] = None,
    website: Optional[str] = None,
    description: Optional[str] = None,
    founded_year: Optional[int] = None,
    parent_company_id: Optional[str] = None
) -> models.Publisher:
    """创建发行商"""
    publisher = models.Publisher(
        name=name,
        country=country,
        website=website,
        description=description,
        founded_year=founded_year,
        parent_company_id=parent_company_id
    )
    db.add(publisher)
    db.commit()
    db.refresh(publisher)
    return publisher


def get_publisher_by_id(db: Session, publisher_id: str) -> Optional[models.Publisher]:
    """根据 ID 获取发行商"""
    return db.query(models.Publisher).filter(models.Publisher.id == publisher_id).first()


def update_publisher(db: Session, publisher: models.Publisher, **kwargs) -> models.Publisher:
    """更新发行商信息"""
    for key, value in kwargs.items():
        if hasattr(publisher, key) and value is not None:
            setattr(publisher, key, value)
    db.commit()
    db.refresh(publisher)
    return publisher


def list_publishers(db: Session) -> List[models.Publisher]:
    """获取发行商列表"""
    return db.query(models.Publisher).all()


# ============================================================================
# 平台相关操作
# ============================================================================

def create_platform(
    db: Session,
    name: str,
    ptype: Optional[str] = None,
    description: Optional[str] = None,
    os_list: Optional[list] = None
) -> models.Platform:
    """创建平台"""
    platform = models.Platform(
        name=name,
        type=ptype,
        description=description,
        os_list=os_list
    )
    db.add(platform)
    db.commit()
    db.refresh(platform)
    return platform


def get_platform_by_id(db: Session, platform_id: str) -> Optional[models.Platform]:
    """根据 ID 获取平台"""
    return db.query(models.Platform).filter(models.Platform.id == platform_id).first()


def list_platforms(db: Session) -> List[models.Platform]:
    """获取平台列表"""
    return db.query(models.Platform).all()


# ============================================================================
# 声优相关操作
# ============================================================================

def create_voice_actor(
    db: Session,
    name: str,
    name_jp: Optional[str] = None,
    gender: Optional[str] = None,
    birthday: Optional[str] = None,
    birthplace: Optional[str] = None,
    biography: Optional[str] = None,
    website: Optional[str] = None
) -> models.VoiceActor:
    """创建声优"""
    voice_actor = models.VoiceActor(
        name=name,
        name_jp=name_jp,
        gender=gender,
        biography=biography,
        website=website
    )
    
    if birthday:
        try:
            voice_actor.birthday = datetime.strptime(birthday, "%Y-%m-%d")
        except ValueError:
            pass
    
    voice_actor.birthplace = birthplace
    db.add(voice_actor)
    db.commit()
    db.refresh(voice_actor)
    return voice_actor


def get_voice_actor_by_id(db: Session, va_id: str) -> Optional[models.VoiceActor]:
    """根据 ID 获取声优"""
    return db.query(models.VoiceActor).filter(models.VoiceActor.id == va_id).first()


def update_voice_actor(db: Session, voice_actor: models.VoiceActor, **kwargs) -> models.VoiceActor:
    """更新声优信息"""
    for key, value in kwargs.items():
        if hasattr(voice_actor, key) and value is not None:
            if key == 'birthday' and isinstance(value, str):
                try:
                    setattr(voice_actor, key, datetime.strptime(value, "%Y-%m-%d"))
                except ValueError:
                    pass
            else:
                setattr(voice_actor, key, value)
    db.commit()
    db.refresh(voice_actor)
    return voice_actor


def list_voice_actors(db: Session) -> List[models.VoiceActor]:
    """获取声优列表"""
    return db.query(models.VoiceActor).all()


# ============================================================================
# 角色相关操作
# ============================================================================

def create_character(
    db: Session,
    name: str,
    gender: Optional[str] = None,
    age_range: Optional[str] = None,
    voice_actor_id: Optional[str] = None,
    is_player_char: int = 0,
    bio: Optional[str] = None,
    image: Optional[str] = None
) -> models.Character:
    """创建游戏角色（角色和游戏的多对多关系通过 GameCharacter 表管理）"""
    character = models.Character(
        name=name,
        gender=gender,
        age_range=age_range,
        voice_actor_id=voice_actor_id,
        is_player_char=is_player_char,
        bio=bio,
        image=image
    )
    db.add(character)
    db.commit()
    db.refresh(character)
    return character


def get_character_by_id(db: Session, character_id: str) -> Optional[models.Character]:
    """根据 ID 获取角色"""
    return db.query(models.Character).filter(models.Character.id == character_id).first()


def update_character(db: Session, character: models.Character, **kwargs) -> models.Character:
    """更新角色信息"""
    for key, value in kwargs.items():
        if hasattr(character, key) and value is not None:
            setattr(character, key, value)
    db.commit()
    db.refresh(character)
    return character


def get_characters_by_game(db: Session, game_id: str) -> List[models.Character]:
    """获取游戏的角色列表（通过 GameCharacter 关联表）"""
    from sqlalchemy import text
    stmt = text("""
        SELECT c.* FROM characters c
        INNER JOIN game_characters gc ON c.id = gc.character_id
        WHERE gc.game_id = :game_id
    """)
    result = db.execute(stmt, {"game_id": game_id}).fetchall()
    # 将结果转换为 Character 对象
    character_ids = [row[0] for row in result]
    if character_ids:
        return db.query(models.Character).filter(models.Character.id.in_(character_ids)).all()
    return []


def add_character_relation(
    db: Session,
    character_id: str,
    related_character_id: str,
    relation_type: str
) -> bool:
    """添加角色社交关系"""
    from sqlalchemy import text
    db.execute(text(
        "INSERT INTO character_relations (character_id, related_character_id, relation_type) VALUES (:cid, :rid, :rt)"
    ), {
        "cid": character_id,
        "rid": related_character_id,
        "rt": relation_type
    })
    db.commit()
    return True


def remove_character_relation(db: Session, character_id: str, related_character_id: str) -> bool:
    """删除角色社交关系"""
    result = db.execute(
        models.character_relations.delete().where(
            models.character_relations.c.character_id == character_id,
            models.character_relations.c.related_character_id == related_character_id
        )
    )
    db.commit()
    return result.rowcount > 0


def get_character_relations(db: Session, character_id: str) -> List:
    """获取角色的所有社交关系"""
    stmt = select(models.character_relations).where(
        models.character_relations.c.character_id == character_id
    )
    return db.execute(stmt).fetchall()


def get_character_outgoing_relations(db: Session, character_id: str) -> List:
    """获取角色发起的关系"""
    stmt = select(models.character_relations).where(
        models.character_relations.c.character_id == character_id
    )
    return db.execute(stmt).fetchall()


def get_character_incoming_relations(db: Session, character_id: str) -> List:
    """获取指向角色的关系"""
    stmt = select(models.character_relations).where(
        models.character_relations.c.related_character_id == character_id
    )
    return db.execute(stmt).fetchall()


# ============================================================================
# 游戏角色关联相关操作
# ============================================================================

def create_game_character(
    db: Session,
    game_id: str,
    character_id: str,
    role_type: str = "OTHER",
    is_main: int = 0,
    unlock_condition: Optional[dict] = None,
    appearance: Optional[str] = None
) -> models.GameCharacter:
    """添加游戏角色关联"""
    gc = models.GameCharacter(
        game_id=game_id,
        character_id=character_id,
        role_type=role_type,
        is_main=is_main,
        unlock_condition=unlock_condition,
        appearance=appearance
    )
    db.add(gc)
    db.commit()
    db.refresh(gc)
    return gc


def get_game_characters(db: Session, game_id: str) -> List[models.GameCharacter]:
    """获取游戏中的角色关联列表"""
    return db.query(models.GameCharacter).filter(
        models.GameCharacter.game_id == game_id
    ).all()


def get_game_character(db: Session, game_id: str, character_id: str) -> Optional[models.GameCharacter]:
    """获取特定游戏角色关联"""
    return db.query(models.GameCharacter).filter(
        models.GameCharacter.game_id == game_id,
        models.GameCharacter.character_id == character_id
    ).first()


def update_game_character(
    db: Session,
    gc: models.GameCharacter,
    **kwargs
) -> models.GameCharacter:
    """更新游戏角色关联"""
    for key, value in kwargs.items():
        if hasattr(gc, key) and value is not None:
            setattr(gc, key, value)
    db.commit()
    db.refresh(gc)
    return gc


# ============================================================================
# 剧情路线相关操作
# ============================================================================

def create_route(
    db: Session,
    name: str,
    game_id: str,
    description: Optional[str] = None,
    is_hidden: int = 0,
    is_main_route: int = 0,
    parent_route_id: Optional[str] = None,
    character_id: Optional[str] = None
) -> models.Route:
    """创建剧情路线"""
    route = models.Route(
        name=name,
        description=description,
        is_hidden=is_hidden,
        is_main_route=is_main_route,
        game_id=game_id,
        parent_route_id=parent_route_id,
        character_id=character_id
    )
    db.add(route)
    db.commit()
    db.refresh(route)
    return route


def get_game_routes(db: Session, game_id: str) -> List[models.Route]:
    """获取游戏剧情路线"""
    return db.query(models.Route).filter(models.Route.game_id == game_id).all()


def get_route_by_id(db: Session, route_id: str) -> Optional[models.Route]:
    """根据 ID 获取路线"""
    return db.query(models.Route).filter(models.Route.id == route_id).first()


def update_route(db: Session, route: models.Route, **kwargs) -> models.Route:
    """更新剧情路线"""
    for key, value in kwargs.items():
        if hasattr(route, key) and value is not None:
            setattr(route, key, value)
    db.commit()
    db.refresh(route)
    return route


def build_route_tree(routes: List[models.Route], parent_id: Optional[str] = None) -> List[dict]:
    """
    递归构建剧情路线树
    
    Args:
        routes: 所有路线列表
        parent_id: 父路线 ID
    
    Returns:
        树形结构的路线列表
    """
    tree = []
    for route in routes:
        if route.parent_route_id == parent_id:
            node = {
                'id': route.id,
                'name': route.name,
                'description': route.description,
                'game_id': route.game_id,
                'parent_route_id': route.parent_route_id,
                'children': build_route_tree(routes, route.id),
                'endings': []
            }
            tree.append(node)
    return tree


def build_route_tree_with_endings(
    routes: List[models.Route],
    endings: List[models.Ending],
    parent_id: Optional[str] = None
) -> List[dict]:
    """
    递归构建剧情路线树（包含结局信息）
    
    Args:
        routes: 所有路线列表
        endings: 所有结局列表
        parent_id: 父路线 ID
    
    Returns:
        树形结构的路线列表（包含结局）
    """
    tree = []
    for route in routes:
        if route.parent_route_id == parent_id:
            route_endings = [
                {'id': e.id, 'name': e.name, 'ending_type': e.ending_type, 'requirements': e.requirements}
                for e in endings if e.route_id == route.id
            ]
            
            node = {
                'id': route.id,
                'name': route.name,
                'description': route.description,
                'game_id': route.game_id,
                'parent_route_id': route.parent_route_id,
                'children': build_route_tree_with_endings(routes, endings, route.id),
                'endings': route_endings
            }
            tree.append(node)
    return tree


# ============================================================================
# 结局相关操作
# ============================================================================

def create_ending(
    db: Session,
    name: str,
    ending_type: str,
    route_id: str,
    requirements: Optional[dict] = None,
    description: Optional[str] = None
) -> models.Ending:
    """创建结局"""
    ending = models.Ending(
        name=name,
        ending_type=ending_type,
        requirements=requirements,
        description=description,
        route_id=route_id
    )
    db.add(ending)
    db.commit()
    db.refresh(ending)
    return ending


def get_route_endings(db: Session, route_id: str) -> List[models.Ending]:
    """获取路线结局列表"""
    return db.query(models.Ending).filter(models.Ending.route_id == route_id).all()


def get_endings_by_route_ids(db: Session, route_ids: List[str]) -> List[models.Ending]:
    """根据路线 ID 列表获取结局"""
    if route_ids:
        return db.query(models.Ending).filter(models.Ending.route_id.in_(route_ids)).all()
    return []


def get_ending_by_id(db: Session, ending_id: str) -> Optional[models.Ending]:
    """根据 ID 获取结局"""
    return db.query(models.Ending).filter(models.Ending.id == ending_id).first()


def update_ending(db: Session, ending: models.Ending, **kwargs) -> models.Ending:
    """更新结局信息"""
    for key, value in kwargs.items():
        if hasattr(ending, key) and value is not None:
            setattr(ending, key, value)
    db.commit()
    db.refresh(ending)
    return ending


# ============================================================================
# 用户游戏库相关操作
# ============================================================================

def add_to_library(
    db: Session,
    user_id: str,
    game_id: str,
    status: str = "想玩",
    rating: Optional[int] = None,
    review: Optional[str] = None
) -> models.UserLibrary:
    """将游戏添加到用户个人库"""
    entry = models.UserLibrary(
        user_id=user_id,
        game_id=game_id,
        status=status,
        rating=rating,
        review=review
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def get_library_entry(db: Session, user_id: str, game_id: str) -> Optional[models.UserLibrary]:
    """获取用户在某游戏的库条目"""
    return db.query(models.UserLibrary).filter(
        models.UserLibrary.user_id == user_id,
        models.UserLibrary.game_id == game_id
    ).first()


def update_library_entry(
    db: Session,
    entry: models.UserLibrary,
    status: Optional[str] = None,
    rating: Optional[int] = None,
    review: Optional[str] = None
) -> models.UserLibrary:
    """更新用户游戏库条目"""
    print(status, rating, review)
    if status is not None:
        # 将字符串转换为 UserStatus 枚举值
        try:
            entry.status = models.UserStatus(status)
        except ValueError:
            raise ValueError(f"无效的游玩状态: {status}，有效值为: 想玩, 游玩中, 已通关, 弃坑, 跳过")
    if rating is not None:
        entry.rating = rating
    if review is not None:
        entry.review = review
    entry.last_updated = datetime.utcnow()
    db.commit()
    db.refresh(entry)
    return entry


def get_user_library(
    db: Session,
    user_id: str,
    status: Optional[str] = None
) -> List[models.UserLibrary]:
    """获取用户的个人游戏库"""
    query = db.query(models.UserLibrary).filter(
        models.UserLibrary.user_id == user_id
    )
    if status:
        query = query.filter(models.UserLibrary.status == status)
    return query.all()


def remove_from_library(db: Session, user_id: str, game_id: str) -> bool:
    """从用户游戏库中移除游戏"""
    entry = db.query(models.UserLibrary).filter(
        models.UserLibrary.user_id == user_id,
        models.UserLibrary.game_id == game_id
    ).first()
    if entry:
        db.delete(entry)
        db.commit()
        return True
    return False


# ============================================================================
# 用户进度相关操作
# ============================================================================

def create_user_progress(
    db: Session,
    user_id: str,
    game_id: str,
    current_route_id: Optional[str] = None,
    unlocked_tags: Optional[list] = None,
    progress_data: Optional[dict] = None
) -> models.UserProgress:
    """创建用户游戏进度"""
    progress = models.UserProgress(
        user_id=user_id,
        game_id=game_id,
        current_route_id=current_route_id,
        unlocked_tags=unlocked_tags,
        progress_data=progress_data
    )
    db.add(progress)
    db.commit()
    db.refresh(progress)
    return progress


def get_user_progress(db: Session, user_id: str, game_id: str) -> Optional[models.UserProgress]:
    """获取用户游戏进度"""
    return db.query(models.UserProgress).filter(
        models.UserProgress.user_id == user_id,
        models.UserProgress.game_id == game_id
    ).first()


def update_user_progress(
    db: Session,
    progress: models.UserProgress,
    current_route_id: Optional[str] = None,
    unlocked_tags: Optional[list] = None,
    progress_data: Optional[dict] = None
) -> models.UserProgress:
    """更新用户游戏进度"""
    if current_route_id is not None:
        progress.current_route_id = current_route_id
    if unlocked_tags is not None:
        progress.unlocked_tags = unlocked_tags
    if progress_data is not None:
        progress.progress_data = progress_data
    progress.last_updated = datetime.utcnow()
    db.commit()
    db.refresh(progress)
    return progress


def upsert_user_progress(
    db: Session,
    user_id: str,
    game_id: str,
    current_route_id: Optional[str] = None,
    unlocked_tags: Optional[list] = None,
    progress_data: Optional[dict] = None
) -> models.UserProgress:
    """创建或更新用户游戏进度"""
    existing = get_user_progress(db, user_id, game_id)
    if existing:
        return update_user_progress(existing, current_route_id, unlocked_tags, progress_data)
    return create_user_progress(db, user_id, game_id, current_route_id, unlocked_tags, progress_data)


# ============================================================================
# 认证相关函数
# ============================================================================

def get_current_user(token: str = Depends(oauth2_scheme)) -> models.User:
    """
    获取当前登录用户
    
    Args:
        token: OAuth2 JWT 令牌
    
    Returns:
        用户对象
    
    Raises:
        HTTPException: 如果令牌无效或用户不存在 (401 Unauthorized)
    """
    from models import Session as DBSession
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = decode_access_token(token)
    except HTTPException:
        raise credentials_exception
    
    # 从 JWT payload 中获取用户 ID
    user_id: str = payload.get("sub")
    if user_id is None:
        raise credentials_exception
    
    db = DBSession()
    try:
        user = get_user_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user
    finally:
        db.close()
