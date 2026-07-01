"""
admin_routes.py - 数据库管理 API 路由

提供所有实体的 CRUD 操作 API，用于管理后台 Web UI。
所有写操作都包装在事务块中，支持失败自动回滚。
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional
from datetime import datetime
import uuid

import models
from models import Session as get_db_session
from main import get_db, get_current_user
from services.auth_service import require_admin
from api.schemas import CharacterRelationUpdate

router = APIRouter(prefix="/api/admin", tags=["admin"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ============================================================================
# 事务保护装饰器辅助函数
# ============================================================================

def transactional_commit(db: Session, operation_name: str = "操作"):
    """安全提交事务
    
    Args:
        db: 数据库会话
        operation_name: 操作名称（用于错误信息）
        
    Raises:
        HTTPException: 当事务提交失败时抛出
    """
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"{operation_name}失败: {str(e)}"
        )


# ============================================================================
# 通用响应模型
# ============================================================================

class ResponseModel:
    def __init__(self, success: bool, message: str = "", data: dict = None):
        self.success = success
        self.message = message
        self.data = data


# ============================================================================
# User (用户) API
# ============================================================================

@router.get("/users", response_model=List[dict])
def list_users(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有用户列表"""
    users = db.query(models.User).all()
    return [{
        'id': u.id,
        'nickname': u.nickname,
        'email': u.email,
        'gender': u.gender.value if u.gender else None,
        'level': u.level,
        'avatar': u.avatar,
        'description': u.description,
        'created_at': u.created_at.isoformat() if u.created_at else None,
        'updated_at': u.updated_at.isoformat() if u.updated_at else None,
    } for u in users]


@router.post("/users", response_model=dict)
def create_user(
    nickname: str = Body(...),
    password: str = Body(...),
    email: str = Body(...),
    gender: Optional[str] = Body(None),
    level: int = Body(1),
    avatar: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建新用户（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    from services.auth_service import hash_password
    
    # 检查重复
    existing = db.query(models.User).filter(
        (models.User.nickname == nickname) | (models.User.email == email)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="昵称或邮箱已存在")
    
    user = models.User(
        nickname=nickname,
        password=hash_password(password),
        email=email,
        gender=models.Gender(gender) if gender else None,
        level=level,
        avatar=avatar,
        description=description
    )
    db.add(user)
    transactional_commit(db, "用户创建")
    db.refresh(user)
    
    return {
        'success': True,
        'message': '用户创建成功',
        'data': {'id': user.id, 'nickname': user.nickname, 'email': user.email}
    }


@router.put("/users/{user_id}", response_model=dict)
def update_user(
    user_id: str,
    nickname: Optional[str] = Body(None),
    email: Optional[str] = Body(None),
    gender: Optional[str] = Body(None),
    level: Optional[int] = Body(None),
    avatar: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新用户信息（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    if nickname:
        existing = db.query(models.User).filter(
            models.User.nickname == nickname, models.User.id != user_id
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="昵称已被使用")
        user.nickname = nickname
    
    if email:
        existing = db.query(models.User).filter(
            models.User.email == email, models.User.id != user_id
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="邮箱已被注册")
        user.email = email
    
    if gender:
        user.gender = models.Gender(gender)
    if level is not None:
        user.level = level
    if avatar is not None:
        user.avatar = avatar
    if description is not None:
        user.description = description
    
    transactional_commit(db, "用户更新")
    return {'success': True, 'message': '用户更新成功'}


@router.delete("/users/{user_id}", response_model=dict)
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除用户（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    db.delete(user)
    transactional_commit(db, "用户删除")
    return {'success': True, 'message': '用户删除成功'}


# ============================================================================
# Game (游戏) API
# ============================================================================

@router.get("/games", response_model=List[dict])
def list_games(
    keyword: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """获取游戏列表"""
    query = db.query(models.Game)
    if keyword:
        query = query.filter(models.Game.title.contains(keyword))
    games = query.all()
    return [{
        'id': g.id,
        'title': g.title,
        'subtitle': g.subtitle,
        'description': g.description,
        'release_date': g.release_date.isoformat() if g.release_date else None,
        'engine': g.engine,
        'is_complete': bool(g.is_complete),
        'dlc_count': g.dlc_count,
        'developer_id': g.developer_id,
        'developer': {'id': g.developer.id, 'name': g.developer.name} if g.developer else None,
        'publisher_id': g.publisher_id,
        'publisher': {'id': g.publisher.id, 'name': g.publisher.name} if g.publisher else None,
        'tags': [{'id': t.id, 'name': t.name} for t in g.tags],
        'platforms': [{'id': p.id, 'name': p.name} for p in g.platforms],
        'created_at': g.created_at.isoformat() if g.created_at else None,
    } for g in games]


@router.post("/games", response_model=dict)
def create_game(
    title: str = Body(...),
    subtitle: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    release_date: Optional[str] = Body(None),
    engine: Optional[str] = Body(None),
    is_complete: bool = Body(False),
    dlc_count: int = Body(0),
    developer_id: Optional[str] = Body(None),
    publisher_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建新游戏（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    game = models.Game(
        title=title,
        subtitle=subtitle,
        description=description,
        release_date=datetime.fromisoformat(release_date) if release_date else None,
        engine=engine,
        is_complete=1 if is_complete else 0,
        dlc_count=dlc_count,
        developer_id=developer_id,
        publisher_id=publisher_id
    )
    db.add(game)
    transactional_commit(db, "游戏创建")
    db.refresh(game)
    return {'success': True, 'message': '游戏创建成功', 'data': {'id': game.id, 'title': game.title}}


@router.put("/games/{game_id}", response_model=dict)
def update_game(
    game_id: str,
    title: Optional[str] = Body(None),
    subtitle: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    release_date: Optional[str] = Body(None),
    engine: Optional[str] = Body(None),
    is_complete: Optional[bool] = Body(None),
    dlc_count: Optional[int] = Body(None),
    developer_id: Optional[str] = Body(None),
    publisher_id: Optional[str] = Body(None),
    tag_ids: Optional[List[str]] = Body(None),
    platform_ids: Optional[List[str]] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新游戏信息（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    
    if title: game.title = title
    if subtitle: game.subtitle = subtitle
    if description: game.description = description
    if release_date: game.release_date = datetime.fromisoformat(release_date)
    if engine: game.engine = engine
    if is_complete is not None: game.is_complete = 1 if is_complete else 0
    if dlc_count is not None: game.dlc_count = dlc_count
    if developer_id: game.developer_id = developer_id
    if publisher_id: game.publisher_id = publisher_id
    
    # 更新标签关联（在同一个事务中）
    if tag_ids is not None:
        game.tags = db.query(models.Tag).filter(models.Tag.id.in_(tag_ids)).all()
    
    # 更新平台关联（在同一个事务中）
    if platform_ids is not None:
        game.platforms = db.query(models.Platform).filter(models.Platform.id.in_(platform_ids)).all()
    
    transactional_commit(db, "游戏更新")
    return {'success': True, 'message': '游戏更新成功'}


@router.delete("/games/{game_id}", response_model=dict)
def delete_game(
    game_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除游戏（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    game = db.query(models.Game).filter(models.Game.id == game_id).first()
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    
    db.delete(game)
    transactional_commit(db, "游戏删除")
    return {'success': True, 'message': '游戏删除成功'}


# ============================================================================
# Tag (标签) API
# ============================================================================

@router.get("/tags", response_model=List[dict])
def list_tags(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有标签"""
    tags = db.query(models.Tag).all()
    return [{'id': t.id, 'name': t.name, 'description': t.description} for t in tags]


@router.post("/tags", response_model=dict)
def create_tag(
    name: str = Body(...),
    description: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建标签（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    existing = db.query(models.Tag).filter(models.Tag.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="标签已存在")
    
    tag = models.Tag(name=name, description=description)
    db.add(tag)
    transactional_commit(db, "标签创建")
    db.refresh(tag)
    return {'success': True, 'message': '标签创建成功', 'data': {'id': tag.id, 'name': tag.name}}


@router.put("/tags/{tag_id}", response_model=dict)
def update_tag(
    tag_id: str,
    name: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新标签（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    if name:
        existing = db.query(models.Tag).filter(models.Tag.name == name, models.Tag.id != tag_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="标签名称已存在")
        tag.name = name
    if description is not None: tag.description = description
    
    transactional_commit(db, "标签更新")
    return {'success': True, 'message': '标签更新成功'}


@router.delete("/tags/{tag_id}", response_model=dict)
def delete_tag(
    tag_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除标签（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    db.delete(tag)
    transactional_commit(db, "标签删除")
    return {'success': True, 'message': '标签删除成功'}


# ============================================================================
# Platform (平台) API
# ============================================================================

@router.get("/platforms", response_model=List[dict])
def list_platforms(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有平台"""
    platforms = db.query(models.Platform).all()
    return [{'id': p.id, 'name': p.name, 'type': p.type, 'os_list': p.os_list, 'description': p.description} for p in platforms]


@router.post("/platforms", response_model=dict)
def create_platform(
    name: str = Body(...),
    type: Optional[str] = Body(None),
    os_list: Optional[List[str]] = Body(None),
    description: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建平台（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    existing = db.query(models.Platform).filter(models.Platform.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="平台已存在")
    
    platform = models.Platform(name=name, type=type, os_list=os_list or [], description=description)
    db.add(platform)
    transactional_commit(db, "平台创建")
    db.refresh(platform)
    return {'success': True, 'message': '平台创建成功', 'data': {'id': platform.id, 'name': platform.name}}


@router.put("/platforms/{platform_id}", response_model=dict)
def update_platform(
    platform_id: str,
    name: Optional[str] = Body(None),
    type: Optional[str] = Body(None),
    os_list: Optional[List[str]] = Body(None),
    description: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新平台（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    platform = db.query(models.Platform).filter(models.Platform.id == platform_id).first()
    if not platform:
        raise HTTPException(status_code=404, detail="平台不存在")
    
    if name is not None: platform.name = name
    if type is not None: platform.type = type
    if os_list is not None: platform.os_list = os_list
    if description is not None: platform.description = description
    
    transactional_commit(db, "平台更新")
    return {'success': True, 'message': '平台更新成功'}


@router.delete("/platforms/{platform_id}", response_model=dict)
def delete_platform(
    platform_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除平台（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    platform = db.query(models.Platform).filter(models.Platform.id == platform_id).first()
    if not platform:
        raise HTTPException(status_code=404, detail="平台不存在")
    
    db.delete(platform)
    transactional_commit(db, "平台删除")
    return {'success': True, 'message': '平台删除成功'}


# ============================================================================
# Developer (开发商) API
# ============================================================================

@router.get("/developers", response_model=List[dict])
def list_developers(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有开发商"""
    developers = db.query(models.Developer).all()
    return [{'id': d.id, 'name': d.name, 'country': d.country, 'website': d.website, 'founded_year': d.founded_year, 'description': d.description} for d in developers]


@router.post("/developers", response_model=dict)
def create_developer(
    name: str = Body(...),
    country: Optional[str] = Body(None),
    website: Optional[str] = Body(None),
    founded_year: Optional[int] = Body(None),
    description: Optional[str] = Body(None),
    parent_company_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建开发商（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    existing = db.query(models.Developer).filter(models.Developer.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="开发商已存在")
    
    developer = models.Developer(name=name, country=country, website=website, founded_year=founded_year, description=description, parent_company_id=parent_company_id)
    db.add(developer)
    transactional_commit(db, "开发商创建")
    db.refresh(developer)
    return {'success': True, 'message': '开发商创建成功', 'data': {'id': developer.id, 'name': developer.name}}


@router.put("/developers/{developer_id}", response_model=dict)
def update_developer(
    developer_id: str,
    name: Optional[str] = Body(None),
    country: Optional[str] = Body(None),
    website: Optional[str] = Body(None),
    founded_year: Optional[int] = Body(None),
    description: Optional[str] = Body(None),
    parent_company_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新开发商（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    developer = db.query(models.Developer).filter(models.Developer.id == developer_id).first()
    if not developer:
        raise HTTPException(status_code=404, detail="开发商不存在")
    
    if name is not None: developer.name = name
    if country is not None: developer.country = country
    if website is not None: developer.website = website
    if founded_year is not None: developer.founded_year = founded_year
    if description is not None: developer.description = description
    if parent_company_id is not None: developer.parent_company_id = parent_company_id
    
    transactional_commit(db, "开发商更新")
    return {'success': True, 'message': '开发商更新成功'}


@router.delete("/developers/{developer_id}", response_model=dict)
def delete_developer(
    developer_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除开发商（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    developer = db.query(models.Developer).filter(models.Developer.id == developer_id).first()
    if not developer:
        raise HTTPException(status_code=404, detail="开发商不存在")
    
    db.delete(developer)
    transactional_commit(db, "开发商删除")
    return {'success': True, 'message': '开发商删除成功'}


# ============================================================================
# Publisher (发行商) API
# ============================================================================

@router.get("/publishers", response_model=List[dict])
def list_publishers(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有发行商"""
    publishers = db.query(models.Publisher).all()
    return [{'id': p.id, 'name': p.name, 'country': p.country, 'website': p.website, 'founded_year': p.founded_year, 'description': p.description} for p in publishers]


@router.post("/publishers", response_model=dict)
def create_publisher(
    name: str = Body(...),
    country: Optional[str] = Body(None),
    website: Optional[str] = Body(None),
    founded_year: Optional[int] = Body(None),
    description: Optional[str] = Body(None),
    parent_company_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建发行商（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    existing = db.query(models.Publisher).filter(models.Publisher.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="发行商已存在")
    
    publisher = models.Publisher(name=name, country=country, website=website, founded_year=founded_year, description=description, parent_company_id=parent_company_id)
    db.add(publisher)
    transactional_commit(db, "发行商创建")
    db.refresh(publisher)
    return {'success': True, 'message': '发行商创建成功', 'data': {'id': publisher.id, 'name': publisher.name}}


@router.put("/publishers/{publisher_id}", response_model=dict)
def update_publisher(
    publisher_id: str,
    name: Optional[str] = Body(None),
    country: Optional[str] = Body(None),
    website: Optional[str] = Body(None),
    founded_year: Optional[int] = Body(None),
    description: Optional[str] = Body(None),
    parent_company_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新发行商（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    publisher = db.query(models.Publisher).filter(models.Publisher.id == publisher_id).first()
    if not publisher:
        raise HTTPException(status_code=404, detail="发行商不存在")
    
    if name is not None: publisher.name = name
    if country is not None: publisher.country = country
    if website is not None: publisher.website = website
    if founded_year is not None: publisher.founded_year = founded_year
    if description is not None: publisher.description = description
    if parent_company_id is not None: publisher.parent_company_id = parent_company_id
    
    transactional_commit(db, "发行商更新")
    return {'success': True, 'message': '发行商更新成功'}


@router.delete("/publishers/{publisher_id}", response_model=dict)
def delete_publisher(
    publisher_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除发行商（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    publisher = db.query(models.Publisher).filter(models.Publisher.id == publisher_id).first()
    if not publisher:
        raise HTTPException(status_code=404, detail="发行商不存在")
    
    db.delete(publisher)
    transactional_commit(db, "发行商删除")
    return {'success': True, 'message': '发行商删除成功'}


# ============================================================================
# VoiceActor (声优) API
# ============================================================================

@router.get("/voice_actors", response_model=List[dict])
def list_voice_actors(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有声优"""
    voice_actors = db.query(models.VoiceActor).all()
    return [{
        'id': v.id, 'name': v.name, 'name_jp': v.name_jp,
        'gender': v.gender.value if v.gender else None,
        'birthday': v.birthday.isoformat() if v.birthday else None,
        'birthplace': v.birthplace, 'biography': v.biography, 'website': v.website
    } for v in voice_actors]


@router.post("/voice_actors", response_model=dict)
def create_voice_actor(
    name: str = Body(...),
    name_jp: Optional[str] = Body(None),
    gender: Optional[str] = Body(None),
    birthday: Optional[str] = Body(None),
    birthplace: Optional[str] = Body(None),
    biography: Optional[str] = Body(None),
    website: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建声优（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    existing = db.query(models.VoiceActor).filter(models.VoiceActor.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="声优已存在")
    
    voice_actor = models.VoiceActor(
        name=name, name_jp=name_jp,
        gender=models.Gender(gender) if gender else None,
        birthday=datetime.fromisoformat(birthday) if birthday else None,
        birthplace=birthplace, biography=biography, website=website
    )
    db.add(voice_actor)
    transactional_commit(db, "声优创建")
    db.refresh(voice_actor)
    return {'success': True, 'message': '声优创建成功', 'data': {'id': voice_actor.id, 'name': voice_actor.name}}


@router.put("/voice_actors/{voice_actor_id}", response_model=dict)
def update_voice_actor(
    voice_actor_id: str,
    name: Optional[str] = Body(None),
    name_jp: Optional[str] = Body(None),
    gender: Optional[str] = Body(None),
    birthday: Optional[str] = Body(None),
    birthplace: Optional[str] = Body(None),
    biography: Optional[str] = Body(None),
    website: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新声优（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    voice_actor = db.query(models.VoiceActor).filter(models.VoiceActor.id == voice_actor_id).first()
    if not voice_actor:
        raise HTTPException(status_code=404, detail="声优不存在")
    
    if name is not None: voice_actor.name = name
    if name_jp is not None: voice_actor.name_jp = name_jp
    if gender is not None: voice_actor.gender = models.Gender(gender)
    if birthday is not None: voice_actor.birthday = datetime.fromisoformat(birthday)
    if birthplace is not None: voice_actor.birthplace = birthplace
    if biography is not None: voice_actor.biography = biography
    if website is not None: voice_actor.website = website
    
    transactional_commit(db, "声优更新")
    return {'success': True, 'message': '声优更新成功'}


@router.delete("/voice_actors/{voice_actor_id}", response_model=dict)
def delete_voice_actor(
    voice_actor_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除声优（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    voice_actor = db.query(models.VoiceActor).filter(models.VoiceActor.id == voice_actor_id).first()
    if not voice_actor:
        raise HTTPException(status_code=404, detail="声优不存在")
    
    db.delete(voice_actor)
    transactional_commit(db, "声优删除")
    return {'success': True, 'message': '声优删除成功'}


# ============================================================================
# CharacterTag (角色属性标签) API
# ============================================================================

@router.get("/character_tags", response_model=List[dict])
def list_character_tags(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """获取所有角色属性标签"""
    tags = db.query(models.CharacterTag).all()
    return [{'id': t.id, 'name': t.name, 'description': t.description, 'category': t.category} for t in tags]


@router.post("/character_tags", response_model=dict)
def create_character_tag(
    name: str = Body(...),
    description: Optional[str] = Body(None),
    category: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建角色属性标签（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    existing = db.query(models.CharacterTag).filter(models.CharacterTag.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="标签已存在")
    
    tag = models.CharacterTag(name=name, description=description, category=category)
    db.add(tag)
    transactional_commit(db, "角色属性标签创建")
    db.refresh(tag)
    return {'success': True, 'message': '角色属性标签创建成功', 'data': {'id': tag.id, 'name': tag.name}}


@router.put("/character_tags/{tag_id}", response_model=dict)
def update_character_tag(
    tag_id: str,
    name: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    category: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新角色属性标签（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    tag = db.query(models.CharacterTag).filter(models.CharacterTag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    if name is not None: tag.name = name
    if description is not None: tag.description = description
    if category is not None: tag.category = category
    
    transactional_commit(db, "角色属性标签更新")
    return {'success': True, 'message': '角色属性标签更新成功'}


@router.delete("/character_tags/{tag_id}", response_model=dict)
def delete_character_tag(
    tag_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除角色属性标签（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    tag = db.query(models.CharacterTag).filter(models.CharacterTag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    db.delete(tag)
    transactional_commit(db, "角色属性标签删除")
    return {'success': True, 'message': '角色属性标签删除成功'}


# ============================================================================
# Character (角色) API
# ============================================================================

@router.get("/characters", response_model=List[dict])
def list_characters(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """获取角色列表"""
    characters = db.query(models.Character).all()
    return [{
        'id': c.id, 'name': c.name,
        'gender': c.gender.value if c.gender else None,
        'age_range': c.age_range, 'image': c.image,
        'voice_actor_id': c.voice_actor_id,
        'voice_actor': {'id': c.voice_actor.id, 'name': c.voice_actor.name} if c.voice_actor else None,
        'is_player_char': bool(c.is_player_char),
        'bio': c.bio,
        'tags': [{'id': t.id, 'name': t.name} for t in c.tags],
    } for c in characters]


@router.post("/characters", response_model=dict)
def create_character(
    name: str = Body(...),
    gender: Optional[str] = Body(None),
    age_range: Optional[str] = Body(None),
    image: Optional[str] = Body(None),
    voice_actor_id: Optional[str] = Body(None),
    is_player_char: bool = Body(False),
    bio: Optional[str] = Body(None),
    tag_ids: Optional[List[str]] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建角色（事务安全，包含标签关联，仅管理员可操作）"""
    require_admin(current_user.level)
    
    character = models.Character(
        name=name,
        gender=models.Gender(gender) if gender else None,
        age_range=age_range, image=image,
        voice_actor_id=voice_actor_id,
        is_player_char=1 if is_player_char else 0,
        bio=bio
    )
    db.add(character)
    
    # 关联标签（在同一个事务中）
    if tag_ids:
        for tag_id in tag_ids:
            tag = db.query(models.CharacterTag).filter(models.CharacterTag.id == tag_id).first()
            if tag:
                character.tags.append(tag)
    
    transactional_commit(db, "角色创建")
    db.refresh(character)
    
    return {'success': True, 'message': '角色创建成功', 'data': {'id': character.id, 'name': character.name}}


@router.put("/characters/{character_id}", response_model=dict)
def update_character(
    character_id: str,
    name: Optional[str] = Body(None),
    gender: Optional[str] = Body(None),
    age_range: Optional[str] = Body(None),
    image: Optional[str] = Body(None),
    voice_actor_id: Optional[str] = Body(None),
    is_player_char: Optional[bool] = Body(None),
    bio: Optional[str] = Body(None),
    tag_ids: Optional[List[str]] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新角色（事务安全，包含标签关联，仅管理员可操作）"""
    require_admin(current_user.level)
    
    character = db.query(models.Character).filter(models.Character.id == character_id).first()
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    if name is not None: character.name = name
    if gender is not None: character.gender = models.Gender(gender)
    if age_range is not None: character.age_range = age_range
    if image is not None: character.image = image
    if voice_actor_id is not None: character.voice_actor_id = voice_actor_id
    if is_player_char is not None: character.is_player_char = 1 if is_player_char else 0
    if bio is not None: character.bio = bio
    
    # 更新标签关联（在同一个事务中）
    if tag_ids is not None:
        character.tags = db.query(models.CharacterTag).filter(models.CharacterTag.id.in_(tag_ids)).all()
    
    transactional_commit(db, "角色更新")
    return {'success': True, 'message': '角色更新成功'}


@router.delete("/characters/{character_id}", response_model=dict)
def delete_character(
    character_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除角色（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    character = db.query(models.Character).filter(models.Character.id == character_id).first()
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    db.delete(character)
    transactional_commit(db, "角色删除")
    return {'success': True, 'message': '角色删除成功'}


# ============================================================================
# Route (剧情路线) API
# ============================================================================

@router.get("/routes", response_model=List[dict])
def list_routes(
    game_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """获取路线列表"""
    query = db.query(models.Route)
    if game_id:
        query = query.filter(models.Route.game_id == game_id)
    routes = query.all()
    return [{
        'id': r.id, 'name': r.name, 'description': r.description,
        'is_hidden': bool(r.is_hidden), 
        'is_main_route': bool(getattr(r, 'is_main_route', 0)),
        'is_active': bool(r.is_active), 'game_id': r.game_id,
        'parent_route_id': r.parent_route_id, 'character_id': r.character_id,
        'game': {'id': r.game.id, 'title': r.game.title} if r.game else None,
    } for r in routes]


@router.post("/routes", response_model=dict)
def create_route(
    name: str = Body(...),
    description: Optional[str] = Body(None),
    is_hidden: bool = Body(False),
    is_main_route: bool = Body(False),
    is_active: bool = Body(True),
    game_id: Optional[str] = Body(None),
    parent_route_id: Optional[str] = Body(None),
    character_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建路线（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    route = models.Route(
        name=name, description=description,
        is_hidden=1 if is_hidden else 0,
        is_main_route=1 if is_main_route else 0,
        is_active=1 if is_active else 0,
        game_id=game_id, parent_route_id=parent_route_id, character_id=character_id
    )
    db.add(route)
    transactional_commit(db, "路线创建")
    db.refresh(route)
    return {'success': True, 'message': '路线创建成功', 'data': {'id': route.id, 'name': route.name}}


@router.put("/routes/{route_id}", response_model=dict)
def update_route(
    route_id: str,
    name: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    is_hidden: Optional[bool] = Body(None),
    is_main_route: Optional[bool] = Body(None),
    is_active: Optional[bool] = Body(None),
    game_id: Optional[str] = Body(None),
    parent_route_id: Optional[str] = Body(None),
    character_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新路线（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    route = db.query(models.Route).filter(models.Route.id == route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="路线不存在")
    
    if name is not None: route.name = name
    if description is not None: route.description = description
    if is_hidden is not None: route.is_hidden = 1 if is_hidden else 0
    if is_main_route is not None: route.is_main_route = 1 if is_main_route else 0
    if is_active is not None: route.is_active = 1 if is_active else 0
    if game_id is not None: route.game_id = game_id
    if parent_route_id is not None: route.parent_route_id = parent_route_id
    if character_id is not None: route.character_id = character_id
    
    transactional_commit(db, "路线更新")
    return {'success': True, 'message': '路线更新成功'}


@router.delete("/routes/{route_id}", response_model=dict)
def delete_route(
    route_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除路线（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    route = db.query(models.Route).filter(models.Route.id == route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="路线不存在")
    
    db.delete(route)
    transactional_commit(db, "路线删除")
    return {'success': True, 'message': '路线删除成功'}


# ============================================================================
# Ending (结局) API
# ============================================================================

@router.get("/endings", response_model=List[dict])
def list_endings(
    route_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """获取结局列表"""
    query = db.query(models.Ending)
    if route_id:
        query = query.filter(models.Ending.route_id == route_id)
    endings = query.all()
    return [{
        'id': e.id, 'name': e.name, 'ending_type': e.ending_type,
        'requirements': e.requirements, 'description': e.description,
        'route_id': e.route_id,
        'route': {'id': e.route.id, 'name': e.route.name} if e.route else None,
    } for e in endings]


@router.post("/endings", response_model=dict)
def create_ending(
    name: str = Body(...),
    ending_type: str = Body(...),
    requirements: Optional[dict] = Body(None),
    description: Optional[str] = Body(None),
    route_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建结局（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    ending = models.Ending(
        name=name, ending_type=ending_type,
        requirements=requirements, description=description, route_id=route_id
    )
    db.add(ending)
    transactional_commit(db, "结局创建")
    db.refresh(ending)
    return {'success': True, 'message': '结局创建成功', 'data': {'id': ending.id, 'name': ending.name}}


@router.put("/endings/{ending_id}", response_model=dict)
def update_ending(
    ending_id: str,
    name: Optional[str] = Body(None),
    ending_type: Optional[str] = Body(None),
    requirements: Optional[str] = Body(None),
    description: Optional[str] = Body(None),
    route_id: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新结局（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    ending = db.query(models.Ending).filter(models.Ending.id == ending_id).first()
    if not ending:
        raise HTTPException(status_code=404, detail="结局不存在")
    
    if name is not None: ending.name = name
    if ending_type is not None: ending.ending_type = ending_type
    if requirements is not None:
        # 处理 requirements：可能是 JSON 字符串或已经是字典
        if isinstance(requirements, str):
            import json
            try:
                ending.requirements = json.loads(requirements)
            except (json.JSONDecodeError, TypeError):
                ending.requirements = None
        else:
            ending.requirements = requirements
    if description is not None: ending.description = description
    if route_id is not None: ending.route_id = route_id
    
    transactional_commit(db, "结局更新")
    return {'success': True, 'message': '结局更新成功'}


@router.delete("/endings/{ending_id}", response_model=dict)
def delete_ending(
    ending_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除结局（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    ending = db.query(models.Ending).filter(models.Ending.id == ending_id).first()
    if not ending:
        raise HTTPException(status_code=404, detail="结局不存在")
    
    db.delete(ending)
    transactional_commit(db, "结局删除")
    return {'success': True, 'message': '结局删除成功'}


# ============================================================================
# GameCharacter (游戏-角色关联) API
# ============================================================================

@router.get("/game_characters", response_model=List[dict])
def list_game_characters(
    game_id: Optional[str] = Query(None),
    character_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """获取游戏-角色关联列表"""
    query = db.query(models.GameCharacter)
    if game_id:
        query = query.filter(models.GameCharacter.game_id == game_id)
    if character_id:
        query = query.filter(models.GameCharacter.character_id == character_id)
    game_characters = query.all()
    
    return [{
        'game_id': gc.game_id,
        'character_id': gc.character_id,
        'role_type': gc.role_type,
        'is_main': bool(gc.is_main),
        'unlock_condition': gc.unlock_condition,
        'appearance': gc.appearance,
        'game': {'id': gc.game.id, 'title': gc.game.title} if gc.game else None,
        'character': {'id': gc.character.id, 'name': gc.character.name} if gc.character else None,
    } for gc in game_characters]


@router.post("/game_characters", response_model=dict)
def create_game_character(
    game_id: str = Body(...),
    character_id: str = Body(...),
    role_type: str = Body('其他'),
    is_main: bool = Body(False),
    unlock_condition: Optional[dict] = Body(None),
    appearance: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建游戏-角色关联（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    # 检查是否已存在
    existing = db.query(models.GameCharacter).filter(
        models.GameCharacter.game_id == game_id,
        models.GameCharacter.character_id == character_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="该游戏-角色关联已存在")
    
    game_character = models.GameCharacter(
        game_id=game_id,
        character_id=character_id,
        role_type=role_type,
        is_main=1 if is_main else 0,
        unlock_condition=unlock_condition,
        appearance=appearance
    )
    db.add(game_character)
    transactional_commit(db, "游戏-角色关联创建")
    db.refresh(game_character)
    return {'success': True, 'message': '游戏-角色关联创建成功', 'data': {'game_id': game_character.game_id, 'character_id': game_character.character_id}}


@router.put("/game_characters/{game_id}/{character_id}", response_model=dict)
def update_game_character(
    game_id: str,
    character_id: str,
    role_type: Optional[str] = Body(None),
    is_main: Optional[bool] = Body(None),
    unlock_condition: Optional[dict] = Body(None),
    appearance: Optional[str] = Body(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新游戏-角色关联（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    game_character = db.query(models.GameCharacter).filter(
        models.GameCharacter.game_id == game_id,
        models.GameCharacter.character_id == character_id
    ).first()
    if not game_character:
        raise HTTPException(status_code=404, detail="游戏-角色关联不存在")
    
    if role_type is not None: game_character.role_type = role_type
    if is_main is not None: game_character.is_main = 1 if is_main else 0
    if unlock_condition is not None: game_character.unlock_condition = unlock_condition
    if appearance is not None: game_character.appearance = appearance
    
    transactional_commit(db, "游戏-角色关联更新")
    return {'success': True, 'message': '游戏-角色关联更新成功'}


@router.delete("/game_characters/{game_id}/{character_id}", response_model=dict)
def delete_game_character(
    game_id: str,
    character_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除游戏-角色关联（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    game_character = db.query(models.GameCharacter).filter(
        models.GameCharacter.game_id == game_id,
        models.GameCharacter.character_id == character_id
    ).first()
    if not game_character:
        raise HTTPException(status_code=404, detail="游戏-角色关联不存在")
    
    db.delete(game_character)
    transactional_commit(db, "游戏-角色关联删除")
    return {'success': True, 'message': '游戏-角色关联删除成功'}


# ============================================================================
# CharacterRelation (角色-角色关系) API
# ============================================================================

@router.get("/character_relations", response_model=List[dict])
def list_character_relations(
    character_id: Optional[str] = Query(None),
    related_character_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """获取角色-角色关系列表"""
    query = db.query(models.character_relations)
    if character_id:
        query = query.filter(models.character_relations.c.character_id == character_id)
    if related_character_id:
        query = query.filter(models.character_relations.c.related_character_id == related_character_id)
    relations = query.all()
    
    result = []
    for r in relations:
        # 查询发起者角色信息
        char_obj = db.query(models.Character).filter(models.Character.id == r.character_id).first()
        # 查询关联角色信息
        related_obj = db.query(models.Character).filter(models.Character.id == r.related_character_id).first()
        result.append({
            'character_id': r.character_id,
            'related_character_id': r.related_character_id,
            'relation_type': r.relation_type,
            'character': {'id': char_obj.id, 'name': char_obj.name} if char_obj else None,
            'related_character': {'id': related_obj.id, 'name': related_obj.name} if related_obj else None,
            'related_name': related_obj.name if related_obj else None,  # 添加这个字段供前端使用
        })
    return result


@router.post("/character_relations", response_model=dict)
def create_character_relation(
    character_id: str = Body(...),
    related_character_id: str = Body(...),
    relation_type: str = Body(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """创建角色-角色关系（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    # 检查是否已存在
    existing = db.query(models.character_relations).filter(
        models.character_relations.c.character_id == character_id,
        models.character_relations.c.related_character_id == related_character_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="该角色关系已存在")
    
    db.execute(
        models.character_relations.insert().values(
            character_id=character_id,
            related_character_id=related_character_id,
            relation_type=relation_type
        )
    )
    transactional_commit(db, "角色-角色关系创建")
    return {'success': True, 'message': '角色-角色关系创建成功', 'data': {'character_id': character_id, 'related_character_id': related_character_id}}


@router.put("/character_relations/{character_id}/{related_character_id}", response_model=dict)
def update_character_relation(
    character_id: str,
    related_character_id: str,
    data: CharacterRelationUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """更新角色-角色关系（事务安全，仅管理员可操作）
    
    注意：relation_type 是必填字段，因为数据库约束为 NOT NULL
    """
    require_admin(current_user.level)
    
    # 验证关系是否存在
    relation = db.execute(
        text("SELECT * FROM character_relations WHERE character_id = :cid AND related_character_id = :rid")
        .bindparams(cid=character_id, rid=related_character_id)
    ).fetchone()
    if not relation:
        raise HTTPException(status_code=404, detail="角色-角色关系不存在")
    
    db.execute(
        text("UPDATE character_relations SET relation_type = :rt WHERE character_id = :cid AND related_character_id = :rid")
        .bindparams(rt=data.relation_type.strip(), cid=character_id, rid=related_character_id)
    )
    transactional_commit(db, "角色-角色关系更新")
    return {'success': True, 'message': '角色-角色关系更新成功'}


@router.delete("/character_relations/{character_id}/{related_character_id}", response_model=dict)
def delete_character_relation(
    character_id: str,
    related_character_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """删除角色-角色关系（事务安全，仅管理员可操作）"""
    require_admin(current_user.level)
    
    relation = db.query(models.character_relations).filter(
        models.character_relations.c.character_id == character_id,
        models.character_relations.c.related_character_id == related_character_id
    ).first()
    if not relation:
        raise HTTPException(status_code=404, detail="角色-角色关系不存在")
    
    db.execute(
        models.character_relations.delete().where(
            models.character_relations.c.character_id == character_id,
            models.character_relations.c.related_character_id == related_character_id
        )
    )
    transactional_commit(db, "角色-角色关系删除")
    return {'success': True, 'message': '角色-角色关系删除成功'}
