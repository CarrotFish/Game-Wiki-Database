"""
add_info.py - 数据库操作方法包装

提供对数据库中各种实体的增删改查操作方法。
所有方法都使用 models.py 中定义的 SQLAlchemy 模型和 Session。
"""

from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

# 导入模型
from models import (
    Base, Session as get_session, engine, init_db,
    User, Game, Developer, Publisher, VoiceActor, Tag, Platform,
    CharacterTag, Character, Route, Ending, UserLibrary, GameCharacter, UserProgress,
    UserStatus, RoleType, Gender,
    hash_password, verify_password,
    game_tags, character_relations, game_platforms, character_tags
)


# ============================================================================
# 通用工具函数
# ============================================================================

def get_db_session() -> Session:
    """获取数据库会话"""
    return get_session()


def commit_session(session: Session):
    """提交会话"""
    session.commit()


def rollback_session(session: Session):
    """回滚会话"""
    session.rollback()


# ============================================================================
# User (用户) 操作方法
# ============================================================================

def create_user(
    nickname: str,
    password: str,
    email: str,
    gender: Optional[Gender] = None,
    level: int = 1
) -> User:
    """
    创建新用户
    
    Args:
        nickname: 用户昵称
        password: 密码（会自动哈希）
        email: 邮箱
        gender: 性别
        level: 用户等级（默认1）
    
    Returns:
        创建的用户对象
    """
    session = get_db_session()
    try:
        # 检查昵称是否已存在
        existing = session.query(User).filter(User.nickname == nickname).first()
        if existing:
            raise ValueError(f"昵称 '{nickname}' 已存在")
        
        # 检查邮箱是否已存在
        existing_email = session.query(User).filter(User.email == email).first()
        if existing_email:
            raise ValueError(f"邮箱 '{email}' 已注册")
        
        user = User(
            nickname=nickname,
            password=hash_password(password),
            email=email,
            gender=gender,
            level=level
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_user_by_id(user_id: str) -> Optional[User]:
    """根据ID获取用户"""
    session = get_db_session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        return user
    finally:
        session.close()


def get_user_by_nickname(nickname: str) -> Optional[User]:
    """根据昵称获取用户"""
    session = get_db_session()
    try:
        user = session.query(User).filter(User.nickname == nickname).first()
        return user
    finally:
        session.close()


def get_user_by_email(email: str) -> Optional[User]:
    """根据邮箱获取用户"""
    session = get_db_session()
    try:
        user = session.query(User).filter(User.email == email).first()
        return user
    finally:
        session.close()


def verify_user_login(username: str, password: str) -> Optional[User]:
    """
    验证用户登录
    
    Args:
        username: 用户名或邮箱
        password: 密码
    
    Returns:
        用户对象（如果验证成功），否则返回 None
    """
    session = get_db_session()
    try:
        # 尝试通过昵称或邮箱查找用户
        user = session.query(User).filter(
            or_(User.nickname == username, User.email == username)
        ).first()
        
        if not user:
            return None
        
        if not verify_password(password, user.password):
            return None
        
        return user
    finally:
        session.close()


def update_user(
    user_id: str,
    nickname: Optional[str] = None,
    email: Optional[str] = None,
    gender: Optional[Gender] = None,
    level: Optional[int] = None,
    avatar: Optional[str] = None,
    description: Optional[str] = None
) -> Optional[User]:
    """
    更新用户信息
    
    Args:
        user_id: 用户ID
        nickname: 新昵称
        email: 新邮箱
        gender: 新性别
        level: 新等级
        avatar: 新头像URL
        description: 新个人简介
    
    Returns:
        更新后的用户对象，如果用户不存在则返回 None
    """
    session = get_db_session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        
        if nickname is not None:
            # 检查昵称是否已被其他用户使用
            existing = session.query(User).filter(
                User.nickname == nickname, User.id != user_id
            ).first()
            if existing:
                raise ValueError(f"昵称 '{nickname}' 已被使用")
            user.nickname = nickname
        
        if email is not None:
            # 检查邮箱是否已被其他用户使用
            existing = session.query(User).filter(
                User.email == email, User.id != user_id
            ).first()
            if existing:
                raise ValueError(f"邮箱 '{email}' 已被注册")
            user.email = email
        
        if gender is not None:
            user.gender = gender
        
        if level is not None:
            user.level = level
        
        if avatar is not None:
            user.avatar = avatar
        
        if description is not None:
            user.description = description
        
        session.commit()
        session.refresh(user)
        return user
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def change_user_password(user_id: str, old_password: str, new_password: str) -> bool:
    """
    修改用户密码
    
    Args:
        user_id: 用户ID
        old_password: 旧密码
        new_password: 新密码
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        
        if not verify_password(old_password, user.password):
            return False
        
        user.password = hash_password(new_password)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def delete_user(user_id: str) -> bool:
    """
    删除用户
    
    Args:
        user_id: 用户ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        
        session.delete(user)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_users(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None
) -> List[User]:
    """
    列出用户
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词（匹配昵称或邮箱）
    
    Returns:
        用户列表
    """
    session = get_db_session()
    try:
        query = session.query(User)
        if keyword:
            query = query.filter(
                or_(
                    User.nickname.like(f"%{keyword}%"),
                    User.email.like(f"%{keyword}%")
                )
            )
        users = query.order_by(User.created_at.desc()).limit(limit).offset(offset).all()
        return users
    finally:
        session.close()


# ============================================================================
# Game (游戏) 操作方法
# ============================================================================

def create_game(
    title: str,
    subtitle: Optional[str] = None,
    description: Optional[str] = None,
    release_date: Optional[datetime] = None,
    engine: Optional[str] = None,
    is_complete: bool = False,
    dlc_count: int = 0,
    developer_id: Optional[str] = None,
    publisher_id: Optional[str] = None
) -> Game:
    """
    创建新游戏
    
    Args:
        title: 游戏标题
        subtitle: 副标题
        description: 游戏简介
        release_date: 发售日期
        engine: 游戏引擎
        is_complete: 是否完结
        dlc_count: DLC数量
        developer_id: 开发商ID
        publisher_id: 发行商ID
    
    Returns:
        创建的游戏对象
    """
    session = get_db_session()
    try:
        game = Game(
            title=title,
            subtitle=subtitle,
            description=description,
            release_date=release_date,
            engine=engine,
            is_complete=1 if is_complete else 0,
            dlc_count=dlc_count,
            developer_id=developer_id,
            publisher_id=publisher_id
        )
        session.add(game)
        session.commit()
        session.refresh(game)
        return game
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_game_by_id(game_id: str) -> Optional[Game]:
    """根据ID获取游戏"""
    session = get_db_session()
    try:
        game = session.query(Game).filter(Game.id == game_id).first()
        return game
    finally:
        session.close()


def update_game(
    game_id: str,
    title: Optional[str] = None,
    subtitle: Optional[str] = None,
    description: Optional[str] = None,
    release_date: Optional[datetime] = None,
    engine: Optional[str] = None,
    is_complete: Optional[bool] = None,
    dlc_count: Optional[int] = None,
    developer_id: Optional[str] = None,
    publisher_id: Optional[str] = None
) -> Optional[Game]:
    """
    更新游戏信息
    
    Args:
        game_id: 游戏ID
        title: 新标题
        subtitle: 新副标题
        description: 新简介
        release_date: 新发售日期
        engine: 新引擎
        is_complete: 新完结状态
        dlc_count: 新DLC数量
        developer_id: 新开发商ID
        publisher_id: 新发行商ID
    
    Returns:
        更新后的游戏对象，如果游戏不存在则返回 None
    """
    session = get_db_session()
    try:
        game = session.query(Game).filter(Game.id == game_id).first()
        if not game:
            return None
        
        if title is not None:
            game.title = title
        if subtitle is not None:
            game.subtitle = subtitle
        if description is not None:
            game.description = description
        if release_date is not None:
            game.release_date = release_date
        if engine is not None:
            game.engine = engine
        if is_complete is not None:
            game.is_complete = 1 if is_complete else 0
        if dlc_count is not None:
            game.dlc_count = dlc_count
        if developer_id is not None:
            game.developer_id = developer_id
        if publisher_id is not None:
            game.publisher_id = publisher_id
        
        session.commit()
        session.refresh(game)
        return game
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_game(game_id: str) -> bool:
    """
    删除游戏
    
    Args:
        game_id: 游戏ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        game = session.query(Game).filter(Game.id == game_id).first()
        if not game:
            return False
        
        session.delete(game)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def search_games(
    keyword: Optional[str] = None,
    tag_name: Optional[str] = None,
    platform_name: Optional[str] = None,
    developer_name: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
) -> List[Game]:
    """
    搜索游戏
    
    Args:
        keyword: 搜索关键词（匹配标题或简介）
        tag_name: 标签名称筛选
        platform_name: 平台名称筛选
        developer_name: 开发商名称筛选
        limit: 返回数量上限
        offset: 偏移量
    
    Returns:
        游戏列表
    """
    session = get_db_session()
    try:
        query = session.query(Game)
        
        if keyword:
            query = query.filter(
                or_(
                    Game.title.like(f"%{keyword}%"),
                    Game.description.like(f"%{keyword}%")
                )
            )
        
        if tag_name:
            query = query.join(Game.tags).filter(Tag.name == tag_name)
        
        if platform_name:
            query = query.join(Game.platforms).filter(Platform.name == platform_name)
        
        if developer_name:
            query = query.filter(Developer.name == developer_name)
        
        games = query.order_by(Game.release_date.desc()).limit(limit).offset(offset).all()
        return games
    finally:
        session.close()


def list_games(
    limit: int = 50,
    offset: int = 0,
    sort_by: str = "release_date"
) -> List[Game]:
    """
    列出游戏
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        sort_by: 排序字段（release_date, title, created_at）
    
    Returns:
        游戏列表
    """
    session = get_db_session()
    try:
        query = session.query(Game)
        
        # 排序
        if sort_by == "title":
            query = query.order_by(Game.title.asc())
        elif sort_by == "created_at":
            query = query.order_by(Game.created_at.desc())
        else:
            query = query.order_by(Game.release_date.desc())
        
        games = query.limit(limit).offset(offset).all()
        return games
    finally:
        session.close()


# ============================================================================
# Developer (开发商) 操作方法
# ============================================================================

def create_developer(
    name: str,
    country: Optional[str] = None,
    website: Optional[str] = None,
    founded_year: Optional[int] = None,
    description: Optional[str] = None,
    parent_company_id: Optional[str] = None
) -> Developer:
    """
    创建新开发商
    
    Args:
        name: 开发商名称
        country: 国家/地区
        website: 官网
        founded_year: 成立年份
        description: 简介
        parent_company_id: 母公司ID
    
    Returns:
        创建的开发商对象
    """
    session = get_db_session()
    try:
        developer = Developer(
            name=name,
            country=country,
            website=website,
            founded_year=founded_year,
            description=description,
            parent_company_id=parent_company_id
        )
        session.add(developer)
        session.commit()
        session.refresh(developer)
        return developer
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_developer_by_id(developer_id: str) -> Optional[Developer]:
    """根据ID获取开发商"""
    session = get_db_session()
    try:
        developer = session.query(Developer).filter(Developer.id == developer_id).first()
        return developer
    finally:
        session.close()


def update_developer(
    developer_id: str,
    name: Optional[str] = None,
    country: Optional[str] = None,
    website: Optional[str] = None,
    founded_year: Optional[int] = None,
    description: Optional[str] = None,
    parent_company_id: Optional[str] = None
) -> Optional[Developer]:
    """
    更新开发商信息
    
    Args:
        developer_id: 开发商ID
        name: 新名称
        country: 新国家/地区
        website: 新官网
        founded_year: 新成立年份
        description: 新简介
        parent_company_id: 新母公司ID
    
    Returns:
        更新后的开发商对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        developer = session.query(Developer).filter(Developer.id == developer_id).first()
        if not developer:
            return None
        
        if name is not None:
            developer.name = name
        if country is not None:
            developer.country = country
        if website is not None:
            developer.website = website
        if founded_year is not None:
            developer.founded_year = founded_year
        if description is not None:
            developer.description = description
        if parent_company_id is not None:
            developer.parent_company_id = parent_company_id
        
        session.commit()
        session.refresh(developer)
        return developer
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_developer(developer_id: str) -> bool:
    """
    删除开发商
    
    Args:
        developer_id: 开发商ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        developer = session.query(Developer).filter(Developer.id == developer_id).first()
        if not developer:
            return False
        
        session.delete(developer)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_developers(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None
) -> List[Developer]:
    """
    列出开发商
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
    
    Returns:
        开发商列表
    """
    session = get_db_session()
    try:
        query = session.query(Developer)
        if keyword:
            query = query.filter(Developer.name.like(f"%{keyword}%"))
        developers = query.limit(limit).offset(offset).all()
        return developers
    finally:
        session.close()


# ============================================================================
# Publisher (发行商) 操作方法
# ============================================================================

def create_publisher(
    name: str,
    country: Optional[str] = None,
    website: Optional[str] = None,
    founded_year: Optional[int] = None,
    description: Optional[str] = None,
    parent_company_id: Optional[str] = None
) -> Publisher:
    """
    创建新发行商
    
    Args:
        name: 发行商名称
        country: 国家/地区
        website: 官网
        founded_year: 成立年份
        description: 简介
        parent_company_id: 母公司ID
    
    Returns:
        创建的发行商对象
    """
    session = get_db_session()
    try:
        publisher = Publisher(
            name=name,
            country=country,
            website=website,
            founded_year=founded_year,
            description=description,
            parent_company_id=parent_company_id
        )
        session.add(publisher)
        session.commit()
        session.refresh(publisher)
        return publisher
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_publisher_by_id(publisher_id: str) -> Optional[Publisher]:
    """根据ID获取发行商"""
    session = get_db_session()
    try:
        publisher = session.query(Publisher).filter(Publisher.id == publisher_id).first()
        return publisher
    finally:
        session.close()


def update_publisher(
    publisher_id: str,
    name: Optional[str] = None,
    country: Optional[str] = None,
    website: Optional[str] = None,
    founded_year: Optional[int] = None,
    description: Optional[str] = None,
    parent_company_id: Optional[str] = None
) -> Optional[Publisher]:
    """
    更新发行商信息
    
    Args:
        publisher_id: 发行商ID
        name: 新名称
        country: 新国家/地区
        website: 新官网
        founded_year: 新成立年份
        description: 新简介
        parent_company_id: 新母公司ID
    
    Returns:
        更新后的发行商对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        publisher = session.query(Publisher).filter(Publisher.id == publisher_id).first()
        if not publisher:
            return None
        
        if name is not None:
            publisher.name = name
        if country is not None:
            publisher.country = country
        if website is not None:
            publisher.website = website
        if founded_year is not None:
            publisher.founded_year = founded_year
        if description is not None:
            publisher.description = description
        if parent_company_id is not None:
            publisher.parent_company_id = parent_company_id
        
        session.commit()
        session.refresh(publisher)
        return publisher
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_publisher(publisher_id: str) -> bool:
    """
    删除发行商
    
    Args:
        publisher_id: 发行商ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        publisher = session.query(Publisher).filter(Publisher.id == publisher_id).first()
        if not publisher:
            return False
        
        session.delete(publisher)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_publishers(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None
) -> List[Publisher]:
    """
    列出发行商
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
    
    Returns:
        发行商列表
    """
    session = get_db_session()
    try:
        query = session.query(Publisher)
        if keyword:
            query = query.filter(Publisher.name.like(f"%{keyword}%"))
        publishers = query.limit(limit).offset(offset).all()
        return publishers
    finally:
        session.close()


# ============================================================================
# VoiceActor (声优) 操作方法
# ============================================================================

def create_voice_actor(
    name: str,
    name_jp: Optional[str] = None,
    gender: Optional[Gender] = None,
    birthday: Optional[datetime] = None,
    birthplace: Optional[str] = None,
    biography: Optional[str] = None,
    website: Optional[str] = None
) -> VoiceActor:
    """
    创建新声优
    
    Args:
        name: 声优名称
        name_jp: 日文原名
        gender: 性别
        birthday: 生日
        birthplace: 出生地
        biography: 简介
        website: 个人网站
    
    Returns:
        创建的声优对象
    """
    session = get_db_session()
    try:
        voice_actor = VoiceActor(
            name=name,
            name_jp=name_jp,
            gender=gender,
            birthday=birthday,
            birthplace=birthplace,
            biography=biography,
            website=website
        )
        session.add(voice_actor)
        session.commit()
        session.refresh(voice_actor)
        return voice_actor
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_voice_actor_by_id(voice_actor_id: str) -> Optional[VoiceActor]:
    """根据ID获取声优"""
    session = get_db_session()
    try:
        voice_actor = session.query(VoiceActor).filter(VoiceActor.id == voice_actor_id).first()
        return voice_actor
    finally:
        session.close()


def update_voice_actor(
    voice_actor_id: str,
    name: Optional[str] = None,
    name_jp: Optional[str] = None,
    gender: Optional[Gender] = None,
    birthday: Optional[datetime] = None,
    birthplace: Optional[str] = None,
    biography: Optional[str] = None,
    website: Optional[str] = None
) -> Optional[VoiceActor]:
    """
    更新声优信息
    
    Args:
        voice_actor_id: 声优ID
        name: 新名称
        name_jp: 新日文原名
        gender: 新性别
        birthday: 新生日
        birthplace: 新出生地
        biography: 新简介
        website: 新个人网站
    
    Returns:
        更新后的声优对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        voice_actor = session.query(VoiceActor).filter(VoiceActor.id == voice_actor_id).first()
        if not voice_actor:
            return None
        
        if name is not None:
            voice_actor.name = name
        if name_jp is not None:
            voice_actor.name_jp = name_jp
        if gender is not None:
            voice_actor.gender = gender
        if birthday is not None:
            voice_actor.birthday = birthday
        if birthplace is not None:
            voice_actor.birthplace = birthplace
        if biography is not None:
            voice_actor.biography = biography
        if website is not None:
            voice_actor.website = website
        
        session.commit()
        session.refresh(voice_actor)
        return voice_actor
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_voice_actor(voice_actor_id: str) -> bool:
    """
    删除声优
    
    Args:
        voice_actor_id: 声优ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        voice_actor = session.query(VoiceActor).filter(VoiceActor.id == voice_actor_id).first()
        if not voice_actor:
            return False
        
        session.delete(voice_actor)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_voice_actors(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None,
    gender: Optional[Gender] = None
) -> List[VoiceActor]:
    """
    列出声优
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
        gender: 性别筛选
    
    Returns:
        声优列表
    """
    session = get_db_session()
    try:
        query = session.query(VoiceActor)
        if keyword:
            query = query.filter(
                or_(
                    VoiceActor.name.like(f"%{keyword}%"),
                    VoiceActor.name_jp.like(f"%{keyword}%") if VoiceActor.name_jp else False
                )
            )
        if gender is not None:
            query = query.filter(VoiceActor.gender == gender)
        voice_actors = query.limit(limit).offset(offset).all()
        return voice_actors
    finally:
        session.close()


# ============================================================================
# Tag (标签) 操作方法
# ============================================================================

def create_tag(
    name: str,
    description: Optional[str] = None,
    synonyms: Optional[List[str]] = None
) -> Tag:
    """
    创建新标签
    
    Args:
        name: 标签名称
        description: 描述
        synonyms: 同义词列表
    
    Returns:
        创建的标签对象
    """
    session = get_db_session()
    try:
        tag = Tag(
            name=name,
            description=description,
            synonyms=synonyms or []
        )
        session.add(tag)
        session.commit()
        session.refresh(tag)
        return tag
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_tag_by_id(tag_id: str) -> Optional[Tag]:
    """根据ID获取标签"""
    session = get_db_session()
    try:
        tag = session.query(Tag).filter(Tag.id == tag_id).first()
        return tag
    finally:
        session.close()


def get_tag_by_name(name: str) -> Optional[Tag]:
    """根据名称获取标签"""
    session = get_db_session()
    try:
        tag = session.query(Tag).filter(Tag.name == name).first()
        return tag
    finally:
        session.close()


def update_tag(
    tag_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    synonyms: Optional[List[str]] = None
) -> Optional[Tag]:
    """
    更新标签信息
    
    Args:
        tag_id: 标签ID
        name: 新名称
        description: 新描述
        synonyms: 新同义词列表
    
    Returns:
        更新后的标签对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        tag = session.query(Tag).filter(Tag.id == tag_id).first()
        if not tag:
            return None
        
        if name is not None:
            tag.name = name
        if description is not None:
            tag.description = description
        if synonyms is not None:
            tag.synonyms = synonyms
        
        session.commit()
        session.refresh(tag)
        return tag
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_tag(tag_id: str) -> bool:
    """
    删除标签
    
    Args:
        tag_id: 标签ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        tag = session.query(Tag).filter(Tag.id == tag_id).first()
        if not tag:
            return False
        
        session.delete(tag)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_tags(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None
) -> List[Tag]:
    """
    列出标签
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
    
    Returns:
        标签列表
    """
    session = get_db_session()
    try:
        query = session.query(Tag)
        if keyword:
            query = query.filter(Tag.name.like(f"%{keyword}%"))
        tags = query.limit(limit).offset(offset).all()
        return tags
    finally:
        session.close()


# ============================================================================
# Platform (平台) 操作方法
# ============================================================================

def create_platform(
    name: str,
    type: Optional[str] = None,
    os_list: Optional[List[str]] = None,
    description: Optional[str] = None
) -> Platform:
    """
    创建新平台
    
    Args:
        name: 平台名称
        type: 平台类型
        os_list: 操作系统列表
        description: 描述
    
    Returns:
        创建的平台对象
    """
    session = get_db_session()
    try:
        platform = Platform(
            name=name,
            type=type,
            os_list=os_list or [],
            description=description
        )
        session.add(platform)
        session.commit()
        session.refresh(platform)
        return platform
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_platform_by_id(platform_id: str) -> Optional[Platform]:
    """根据ID获取平台"""
    session = get_db_session()
    try:
        platform = session.query(Platform).filter(Platform.id == platform_id).first()
        return platform
    finally:
        session.close()


def get_platform_by_name(name: str) -> Optional[Platform]:
    """根据名称获取平台"""
    session = get_db_session()
    try:
        platform = session.query(Platform).filter(Platform.name == name).first()
        return platform
    finally:
        session.close()


def update_platform(
    platform_id: str,
    name: Optional[str] = None,
    type: Optional[str] = None,
    os_list: Optional[List[str]] = None,
    description: Optional[str] = None
) -> Optional[Platform]:
    """
    更新平台信息
    
    Args:
        platform_id: 平台ID
        name: 新名称
        type: 新类型
        os_list: 新操作系统列表
        description: 新描述
    
    Returns:
        更新后的平台对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        platform = session.query(Platform).filter(Platform.id == platform_id).first()
        if not platform:
            return None
        
        if name is not None:
            platform.name = name
        if type is not None:
            platform.type = type
        if os_list is not None:
            platform.os_list = os_list
        if description is not None:
            platform.description = description
        
        session.commit()
        session.refresh(platform)
        return platform
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_platform(platform_id: str) -> bool:
    """
    删除平台
    
    Args:
        platform_id: 平台ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        platform = session.query(Platform).filter(Platform.id == platform_id).first()
        if not platform:
            return False
        
        session.delete(platform)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_platforms(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None
) -> List[Platform]:
    """
    列出平台
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
    
    Returns:
        平台列表
    """
    session = get_db_session()
    try:
        query = session.query(Platform)
        if keyword:
            query = query.filter(Platform.name.like(f"%{keyword}%"))
        platforms = query.limit(limit).offset(offset).all()
        return platforms
    finally:
        session.close()


# ============================================================================
# CharacterTag (角色属性标签) 操作方法
# ============================================================================

def create_character_tag(
    name: str,
    description: Optional[str] = None,
    category: Optional[str] = None
) -> CharacterTag:
    """
    创建新角色属性标签
    
    Args:
        name: 标签名称
        description: 描述
        category: 分类（性格/外貌/身份/其他）
    
    Returns:
        创建的角色属性标签对象
    """
    session = get_db_session()
    try:
        character_tag = CharacterTag(
            name=name,
            description=description,
            category=category
        )
        session.add(character_tag)
        session.commit()
        session.refresh(character_tag)
        return character_tag
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_character_tag_by_id(tag_id: str) -> Optional[CharacterTag]:
    """根据ID获取角色属性标签"""
    session = get_db_session()
    try:
        tag = session.query(CharacterTag).filter(CharacterTag.id == tag_id).first()
        return tag
    finally:
        session.close()


def get_character_tag_by_name(name: str) -> Optional[CharacterTag]:
    """根据名称获取角色属性标签"""
    session = get_db_session()
    try:
        tag = session.query(CharacterTag).filter(CharacterTag.name == name).first()
        return tag
    finally:
        session.close()


def update_character_tag(
    tag_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    category: Optional[str] = None
) -> Optional[CharacterTag]:
    """
    更新角色属性标签信息
    
    Args:
        tag_id: 标签ID
        name: 新名称
        description: 新描述
        category: 新分类
    
    Returns:
        更新后的角色属性标签对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        tag = session.query(CharacterTag).filter(CharacterTag.id == tag_id).first()
        if not tag:
            return None
        
        if name is not None:
            tag.name = name
        if description is not None:
            tag.description = description
        if category is not None:
            tag.category = category
        
        session.commit()
        session.refresh(tag)
        return tag
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_character_tag(tag_id: str) -> bool:
    """
    删除角色属性标签
    
    Args:
        tag_id: 标签ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        tag = session.query(CharacterTag).filter(CharacterTag.id == tag_id).first()
        if not tag:
            return False
        
        session.delete(tag)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_character_tags(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None,
    category: Optional[str] = None
) -> List[CharacterTag]:
    """
    列出角色属性标签
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
        category: 分类筛选
    
    Returns:
        角色属性标签列表
    """
    session = get_db_session()
    try:
        query = session.query(CharacterTag)
        if keyword:
            query = query.filter(CharacterTag.name.like(f"%{keyword}%"))
        if category is not None:
            query = query.filter(CharacterTag.category == category)
        tags = query.limit(limit).offset(offset).all()
        return tags
    finally:
        session.close()


# ============================================================================
# Character (角色) 操作方法
# ============================================================================

def create_character(
    name: str,
    gender: Optional[Gender] = None,
    age_range: Optional[str] = None,
    image: Optional[str] = None,
    voice_actor_id: Optional[str] = None,
    is_player_char: bool = False,
    bio: Optional[str] = None
) -> Character:
    """
    创建新角色
    
    Args:
        name: 角色名称
        gender: 性别
        age_range: 年龄段
        image: 图片URL
        voice_actor_id: 声优ID
        is_player_char: 是否玩家可操作角色
        bio: 角色传记
    
    Returns:
        创建的角色对象
    """
    session = get_db_session()
    try:
        character = Character(
            name=name,
            gender=gender,
            age_range=age_range,
            image=image,
            voice_actor_id=voice_actor_id,
            is_player_char=1 if is_player_char else 0,
            bio=bio
        )
        session.add(character)
        session.commit()
        session.refresh(character)
        return character
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_character_by_id(character_id: str) -> Optional[Character]:
    """根据ID获取角色"""
    session = get_db_session()
    try:
        character = session.query(Character).filter(Character.id == character_id).first()
        return character
    finally:
        session.close()


def update_character(
    character_id: str,
    name: Optional[str] = None,
    gender: Optional[Gender] = None,
    age_range: Optional[str] = None,
    image: Optional[str] = None,
    voice_actor_id: Optional[str] = None,
    is_player_char: Optional[bool] = None,
    bio: Optional[str] = None
) -> Optional[Character]:
    """
    更新角色信息
    
    Args:
        character_id: 角色ID
        name: 新名称
        gender: 新性别
        age_range: 新年龄段
        image: 新图片URL
        voice_actor_id: 新声优ID
        is_player_char: 新玩家可操作状态
        bio: 新角色传记
    
    Returns:
        更新后的角色对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        character = session.query(Character).filter(Character.id == character_id).first()
        if not character:
            return None
        
        if name is not None:
            character.name = name
        if gender is not None:
            character.gender = gender
        if age_range is not None:
            character.age_range = age_range
        if image is not None:
            character.image = image
        if voice_actor_id is not None:
            character.voice_actor_id = voice_actor_id
        if is_player_char is not None:
            character.is_player_char = 1 if is_player_char else 0
        if bio is not None:
            character.bio = bio
        
        session.commit()
        session.refresh(character)
        return character
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_character(character_id: str) -> bool:
    """
    删除角色
    
    Args:
        character_id: 角色ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        character = session.query(Character).filter(Character.id == character_id).first()
        if not character:
            return False
        
        session.delete(character)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def list_characters(
    limit: int = 50,
    offset: int = 0,
    keyword: Optional[str] = None,
    game_id: Optional[str] = None,
    gender: Optional[Gender] = None
) -> List[Character]:
    """
    列出角色
    
    Args:
        limit: 返回数量上限
        offset: 偏移量
        keyword: 搜索关键词
        game_id: 游戏ID筛选
        gender: 性别筛选
    
    Returns:
        角色列表
    """
    session = get_db_session()
    try:
        query = session.query(Character)
        if keyword:
            query = query.filter(Character.name.like(f"%{keyword}%"))
        if game_id is not None:
            query = query.filter(Character.game_id == game_id)
        if gender is not None:
            query = query.filter(Character.gender == gender)
        characters = query.limit(limit).offset(offset).all()
        return characters
    finally:
        session.close()


# ============================================================================
# Route (剧情路线) 操作方法
# ============================================================================

def create_route(
    name: str,
    description: Optional[str] = None,
    is_hidden: bool = False,
    is_active: bool = True,
    game_id: Optional[str] = None,
    parent_route_id: Optional[str] = None,
    character_id: Optional[str] = None
) -> Route:
    """
    创建新剧情路线
    
    Args:
        name: 路线名称
        description: 路线描述
        is_hidden: 是否隐藏路线
        is_active: 是否激活
        game_id: 所属游戏ID
        parent_route_id: 父路线ID
        character_id: 关联角色ID
    
    Returns:
        创建的路线对象
    """
    session = get_db_session()
    try:
        route = Route(
            name=name,
            description=description,
            is_hidden=1 if is_hidden else 0,
            is_active=1 if is_active else 0,
            game_id=game_id,
            parent_route_id=parent_route_id,
            character_id=character_id
        )
        session.add(route)
        session.commit()
        session.refresh(route)
        return route
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_route_by_id(route_id: str) -> Optional[Route]:
    """根据ID获取路线"""
    session = get_db_session()
    try:
        route = session.query(Route).filter(Route.id == route_id).first()
        return route
    finally:
        session.close()


def update_route(
    route_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    is_hidden: Optional[bool] = None,
    is_active: Optional[bool] = None,
    game_id: Optional[str] = None,
    parent_route_id: Optional[str] = None,
    character_id: Optional[str] = None
) -> Optional[Route]:
    """
    更新路线信息
    
    Args:
        route_id: 路线ID
        name: 新名称
        description: 新描述
        is_hidden: 新隐藏状态
        is_active: 新激活状态
        game_id: 新所属游戏ID
        parent_route_id: 新父路线ID
        character_id: 新关联角色ID
    
    Returns:
        更新后的路线对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        route = session.query(Route).filter(Route.id == route_id).first()
        if not route:
            return None
        
        if name is not None:
            route.name = name
        if description is not None:
            route.description = description
        if is_hidden is not None:
            route.is_hidden = 1 if is_hidden else 0
        if is_active is not None:
            route.is_active = 1 if is_active else 0
        if game_id is not None:
            route.game_id = game_id
        if parent_route_id is not None:
            route.parent_route_id = parent_route_id
        if character_id is not None:
            route.character_id = character_id
        
        session.commit()
        session.refresh(route)
        return route
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_route(route_id: str) -> bool:
    """
    删除路线
    
    Args:
        route_id: 路线ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        route = session.query(Route).filter(Route.id == route_id).first()
        if not route:
            return False
        
        session.delete(route)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def get_routes_by_game(game_id: str) -> List[Route]:
    """
    获取游戏的所有路线
    
    Args:
        game_id: 游戏ID
    
    Returns:
        路线列表
    """
    session = get_db_session()
    try:
        routes = session.query(Route).filter(
            Route.game_id == game_id,
            Route.parent_route_id.is_(None)
        ).all()
        return routes
    finally:
        session.close()


# ============================================================================
# Ending (结局) 操作方法
# ============================================================================

def create_ending(
    name: str,
    ending_type: str,
    requirements: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    route_id: Optional[str] = None
) -> Ending:
    """
    创建新结局
    
    Args:
        name: 结局名称
        ending_type: 结局类型（true ending / HE / BE 等）
        requirements: 触发条件（字典格式）
        description: 结局描述
        route_id: 所属路线ID
    
    Returns:
        创建的结局对象
    """
    session = get_db_session()
    try:
        ending = Ending(
            name=name,
            ending_type=ending_type,
            requirements=requirements,
            description=description,
            route_id=route_id
        )
        session.add(ending)
        session.commit()
        session.refresh(ending)
        return ending
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_ending_by_id(ending_id: str) -> Optional[Ending]:
    """根据ID获取结局"""
    session = get_db_session()
    try:
        ending = session.query(Ending).filter(Ending.id == ending_id).first()
        return ending
    finally:
        session.close()


def update_ending(
    ending_id: str,
    name: Optional[str] = None,
    ending_type: Optional[str] = None,
    requirements: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    route_id: Optional[str] = None
) -> Optional[Ending]:
    """
    更新结局信息
    
    Args:
        ending_id: 结局ID
        name: 新名称
        ending_type: 新类型
        requirements: 新触发条件
        description: 新描述
        route_id: 新所属路线ID
    
    Returns:
        更新后的结局对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        ending = session.query(Ending).filter(Ending.id == ending_id).first()
        if not ending:
            return None
        
        if name is not None:
            ending.name = name
        if ending_type is not None:
            ending.ending_type = ending_type
        if requirements is not None:
            ending.requirements = requirements
        if description is not None:
            ending.description = description
        if route_id is not None:
            ending.route_id = route_id
        
        session.commit()
        session.refresh(ending)
        return ending
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_ending(ending_id: str) -> bool:
    """
    删除结局
    
    Args:
        ending_id: 结局ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        ending = session.query(Ending).filter(Ending.id == ending_id).first()
        if not ending:
            return False
        
        session.delete(ending)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def get_endings_by_route(route_id: str) -> List[Ending]:
    """
    获取路线的所有结局
    
    Args:
        route_id: 路线ID
    
    Returns:
        结局列表
    """
    session = get_db_session()
    try:
        endings = session.query(Ending).filter(Ending.route_id == route_id).all()
        return endings
    finally:
        session.close()


# ============================================================================
# UserLibrary (用户游戏库) 操作方法
# ============================================================================

def add_to_library(
    user_id: str,
    game_id: str,
    status: UserStatus = UserStatus.WISHLIST,
    rating: Optional[int] = None,
    review: Optional[str] = None
) -> UserLibrary:
    """
    添加游戏到用户库
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
        status: 游玩状态
        rating: 评分（1-5）
        review: 评测
    
    Returns:
        用户游戏库记录对象
    """
    session = get_db_session()
    try:
        # 检查是否已存在
        existing = session.query(UserLibrary).filter(
            UserLibrary.user_id == user_id,
            UserLibrary.game_id == game_id
        ).first()
        
        if existing:
            # 更新现有记录
            existing.status = status
            existing.rating = rating
            existing.review = review
            existing.last_updated = datetime.utcnow()
            session.commit()
            session.refresh(existing)
            return existing
        else:
            # 创建新记录
            library_entry = UserLibrary(
                user_id=user_id,
                game_id=game_id,
                status=status,
                rating=rating,
                review=review
            )
            session.add(library_entry)
            session.commit()
            session.refresh(library_entry)
            return library_entry
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_library_entry(user_id: str, game_id: str) -> Optional[UserLibrary]:
    """
    获取用户游戏库中的单条记录
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
    
    Returns:
        用户游戏库记录对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        entry = session.query(UserLibrary).filter(
            UserLibrary.user_id == user_id,
            UserLibrary.game_id == game_id
        ).first()
        return entry
    finally:
        session.close()


def get_user_library(user_id: str) -> List[UserLibrary]:
    """
    获取用户的游戏库
    
    Args:
        user_id: 用户ID
    
    Returns:
        用户游戏库记录列表
    """
    session = get_db_session()
    try:
        entries = session.query(UserLibrary).filter(
            UserLibrary.user_id == user_id
        ).order_by(UserLibrary.last_updated.desc()).all()
        return entries
    finally:
        session.close()


def update_library_entry(
    user_id: str,
    game_id: str,
    status: Optional[UserStatus] = None,
    rating: Optional[int] = None,
    review: Optional[str] = None
) -> Optional[UserLibrary]:
    """
    更新用户游戏库记录
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
        status: 新状态
        rating: 新评分
        review: 新评测
    
    Returns:
        更新后的记录对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        entry = session.query(UserLibrary).filter(
            UserLibrary.user_id == user_id,
            UserLibrary.game_id == game_id
        ).first()
        
        if not entry:
            return None
        
        if status is not None:
            entry.status = status
        if rating is not None:
            entry.rating = rating
        if review is not None:
            entry.review = review
        entry.last_updated = datetime.utcnow()
        
        session.commit()
        session.refresh(entry)
        return entry
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def remove_from_library(user_id: str, game_id: str) -> bool:
    """
    从用户游戏库中移除游戏
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        entry = session.query(UserLibrary).filter(
            UserLibrary.user_id == user_id,
            UserLibrary.game_id == game_id
        ).first()
        
        if not entry:
            return False
        
        session.delete(entry)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


# ============================================================================
# GameCharacter (游戏角色关联) 操作方法
# ============================================================================

def add_game_character(
    game_id: str,
    character_id: str,
    role_type: str = "OTHER",
    is_main: bool = False,
    unlock_condition: Optional[Dict[str, Any]] = None,
    appearance: Optional[str] = None
) -> GameCharacter:
    """
    添加游戏角色关联
    
    Args:
        game_id: 游戏ID
        character_id: 角色ID
        role_type: 角色类型
        is_main: 是否主要角色
        unlock_condition: 解锁条件
        appearance: 出场描述
    
    Returns:
        游戏角色关联对象
    """
    session = get_db_session()
    try:
        # 检查是否已存在
        existing = session.query(GameCharacter).filter(
            GameCharacter.game_id == game_id,
            GameCharacter.character_id == character_id
        ).first()
        
        if existing:
            # 更新现有记录
            if role_type is not None:
                existing.role_type = role_type
            if is_main is not None:
                existing.is_main = 1 if is_main else 0
            if unlock_condition is not None:
                existing.unlock_condition = unlock_condition
            if appearance is not None:
                existing.appearance = appearance
            session.commit()
            session.refresh(existing)
            return existing
        else:
            game_char = GameCharacter(
                game_id=game_id,
                character_id=character_id,
                role_type=role_type,
                is_main=1 if is_main else 0,
                unlock_condition=unlock_condition,
                appearance=appearance
            )
            session.add(game_char)
            session.commit()
            session.refresh(game_char)
            return game_char
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_game_characters_by_game(game_id: str) -> List[GameCharacter]:
    """
    获取游戏的所有角色关联
    
    Args:
        game_id: 游戏ID
    
    Returns:
        游戏角色关联列表
    """
    session = get_db_session()
    try:
        characters = session.query(GameCharacter).filter(
            GameCharacter.game_id == game_id
        ).all()
        return characters
    finally:
        session.close()


def remove_game_character(game_id: str, character_id: str) -> bool:
    """
    移除游戏角色关联
    
    Args:
        game_id: 游戏ID
        character_id: 角色ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        game_char = session.query(GameCharacter).filter(
            GameCharacter.game_id == game_id,
            GameCharacter.character_id == character_id
        ).first()
        
        if not game_char:
            return False
        
        session.delete(game_char)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


# ============================================================================
# UserProgress (用户游戏进度) 操作方法
# ============================================================================

def create_user_progress(
    user_id: str,
    game_id: str,
    current_route_id: Optional[str] = None,
    unlocked_tags: Optional[List[str]] = None,
    progress_data: Optional[Dict[str, Any]] = None
) -> UserProgress:
    """
    创建用户游戏进度
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
        current_route_id: 当前路线ID
        unlocked_tags: 已解锁标签列表
        progress_data: 进度数据
    
    Returns:
        用户游戏进度对象
    """
    session = get_db_session()
    try:
        # 检查是否已存在
        existing = session.query(UserProgress).filter(
            UserProgress.user_id == user_id,
            UserProgress.game_id == game_id
        ).first()
        
        if existing:
            return existing
        
        progress = UserProgress(
            user_id=user_id,
            game_id=game_id,
            current_route_id=current_route_id,
            unlocked_tags=unlocked_tags or [],
            progress_data=progress_data or {}
        )
        session.add(progress)
        session.commit()
        session.refresh(progress)
        return progress
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_user_progress(user_id: str, game_id: str) -> Optional[UserProgress]:
    """
    获取用户游戏进度
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
    
    Returns:
        用户游戏进度对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        progress = session.query(UserProgress).filter(
            UserProgress.user_id == user_id,
            UserProgress.game_id == game_id
        ).first()
        return progress
    finally:
        session.close()


def update_user_progress(
    user_id: str,
    game_id: str,
    current_route_id: Optional[str] = None,
    unlocked_tags: Optional[List[str]] = None,
    progress_data: Optional[Dict[str, Any]] = None
) -> Optional[UserProgress]:
    """
    更新用户游戏进度
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
        current_route_id: 新当前路线ID
        unlocked_tags: 新已解锁标签列表
        progress_data: 新进度数据
    
    Returns:
        更新后的进度对象，如果不存在则返回 None
    """
    session = get_db_session()
    try:
        progress = session.query(UserProgress).filter(
            UserProgress.user_id == user_id,
            UserProgress.game_id == game_id
        ).first()
        
        if not progress:
            return None
        
        if current_route_id is not None:
            progress.current_route_id = current_route_id
        if unlocked_tags is not None:
            progress.unlocked_tags = unlocked_tags
        if progress_data is not None:
            progress.progress_data = progress_data
        
        session.commit()
        session.refresh(progress)
        return progress
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def delete_user_progress(user_id: str, game_id: str) -> bool:
    """
    删除用户游戏进度
    
    Args:
        user_id: 用户ID
        game_id: 游戏ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        progress = session.query(UserProgress).filter(
            UserProgress.user_id == user_id,
            UserProgress.game_id == game_id
        ).first()
        
        if not progress:
            return False
        
        session.delete(progress)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


# ============================================================================
# 关系管理操作
# ============================================================================

def add_tag_to_game(game_id: str, tag_id: str) -> bool:
    """
    为游戏添加标签
    
    Args:
        game_id: 游戏ID
        tag_id: 标签ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = game_tags.insert().values(game_id=game_id, tag_id=tag_id)
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def remove_tag_from_game(game_id: str, tag_id: str) -> bool:
    """
    移除游戏的标签
    
    Args:
        game_id: 游戏ID
        tag_id: 标签ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = game_tags.delete().where(
            and_(game_tags.c.game_id == game_id, game_tags.c.tag_id == tag_id)
        )
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def add_platform_to_game(game_id: str, platform_id: str, release_date: Optional[datetime] = None, region: Optional[str] = None) -> bool:
    """
    为游戏添加平台
    
    Args:
        game_id: 游戏ID
        platform_id: 平台ID
        release_date: 发售日期
        region: 发售地区
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = game_platforms.insert().values(
            game_id=game_id,
            platform_id=platform_id,
            release_date=release_date,
            region=region
        )
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def remove_platform_from_game(game_id: str, platform_id: str) -> bool:
    """
    移除游戏的平台
    
    Args:
        game_id: 游戏ID
        platform_id: 平台ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = game_platforms.delete().where(
            and_(game_platforms.c.game_id == game_id, game_platforms.c.platform_id == platform_id)
        )
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def add_character_tag(character_id: str, tag_id: str) -> bool:
    """
    为角色添加属性标签
    
    Args:
        character_id: 角色ID
        tag_id: 标签ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = character_tags.insert().values(character_id=character_id, tag_id=tag_id)
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def remove_character_tag(character_id: str, tag_id: str) -> bool:
    """
    移除角色的属性标签
    
    Args:
        character_id: 角色ID
        tag_id: 标签ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = character_tags.delete().where(
            and_(character_tags.c.character_id == character_id, character_tags.c.tag_id == tag_id)
        )
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def add_character_relation(character_id: str, related_character_id: str, relation_type: str = "朋友") -> bool:
    """
    添加角色关系
    
    Args:
        character_id: 角色ID
        related_character_id: 关联角色ID
        relation_type: 关系类型
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = character_relations.insert().values(
            character_id=character_id,
            related_character_id=related_character_id,
            relation_type=relation_type
        )
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def remove_character_relation(character_id: str, related_character_id: str) -> bool:
    """
    移除角色关系
    
    Args:
        character_id: 角色ID
        related_character_id: 关联角色ID
    
    Returns:
        是否成功
    """
    session = get_db_session()
    try:
        stmt = character_relations.delete().where(
            and_(
                character_relations.c.character_id == character_id,
                character_relations.c.related_character_id == related_character_id
            )
        )
        session.execute(stmt)
        session.commit()
        return True
    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


# ============================================================================
# 初始化入口
# ============================================================================

if __name__ == "__main__":
    print("数据库操作方法包装模块 - add_info.py")
    print("使用方法:")
    print("  from add_info import create_user, get_user_by_id, ...")
    print("")
    print("可用功能:")
    print("  - 用户管理: create_user, update_user, delete_user, verify_user_login")
    print("  - 游戏管理: create_game, update_game, delete_game, search_games")
    print("  - 开发商管理: create_developer, update_developer, delete_developer")
    print("  - 发行商管理: create_publisher, update_publisher, delete_publisher")
    print("  - 声优管理: create_voice_actor, update_voice_actor, delete_voice_actor")
    print("  - 标签管理: create_tag, update_tag, delete_tag")
    print("  - 平台管理: create_platform, update_platform, delete_platform")
    print("  - 角色属性标签: create_character_tag, update_character_tag, delete_character_tag")
    print("  - 角色管理: create_character, update_character, delete_character")
    print("  - 路线管理: create_route, update_route, delete_route")
    print("  - 结局管理: create_ending, update_ending, delete_ending")
    print("  - 用户游戏库: add_to_library, get_user_library, remove_from_library")
    print("  - 游戏角色关联: add_game_character, remove_game_character")
    print("  - 用户游戏进度: create_user_progress, update_user_progress, delete_user_progress")
    print("  - 关系管理: add_tag_to_game, add_character_tag, add_character_relation")