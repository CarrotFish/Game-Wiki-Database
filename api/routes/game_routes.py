"""
游戏路由 - 游戏、标签、开发商、发行商、平台相关 API
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List, Optional
import models
import functions
from services.response_service import serialize_user_response, serialize_game_response, serialize_library_entry
from services.auth_service import require_admin
from api.schemas import (
    GameCreate, GameResponse, TagCreate, TagResponse,
    DeveloperCreate, DeveloperResponse, PublisherCreate, PublisherResponse,
    PlatformCreate, PlatformResponse
)

router = APIRouter(tags=["游戏管理"])


def get_db():
    """获取数据库会话的依赖函数"""
    from models import Session
    session = Session()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
# 游戏 API
# ============================================================================

@router.post("/api/games", response_model=GameResponse, status_code=201)
async def create_game(game_data: GameCreate, db: Session = Depends(get_db)):
    """创建新游戏"""
    game = functions.create_game(
        db=db,
        title=game_data.title,
        description=game_data.description,
        release_date=game_data.release_date,
        engine=game_data.engine,
        developer_id=game_data.developer_id,
        publisher_id=game_data.publisher_id
    )

    return GameResponse(
        id=game.id,
        title=game.title,
        description=game.description,
        release_date=game.release_date.isoformat() if game.release_date else None,
        engine=game.engine,
        developer_id=game.developer_id,
        publisher_id=game.publisher_id,
        tags=[],
        platforms=[]
    )


@router.get("/api/games", response_model=List[GameResponse])
async def list_games(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    tag: Optional[str] = Query(None, description="按标签名称过滤"),
    developer: Optional[str] = Query(None, description="按开发商名称过滤"),
    platform: Optional[str] = Query(None, description="按平台名称过滤"),
    db: Session = Depends(get_db)
):
    """获取游戏列表（支持分页和过滤）"""
    games = functions.list_games(db, page, size, tag, developer, platform)

    result = []
    for game in games:
        result.append(GameResponse(
            id=game.id,
            title=game.title,
            description=game.description,
            release_date=game.release_date.isoformat() if game.release_date else None,
            engine=game.engine,
            developer_id=game.developer_id,
            publisher_id=game.publisher_id,
            tags=[
                {"id": t.id, "name": t.name}
                for t in game.tags
            ],
            platforms=[
                {"id": p.id, "name": p.name}
                for p in game.platforms
            ]
        ))

    return result


@router.get("/api/games/{game_id}", response_model=GameResponse)
async def get_game(game_id: str, db: Session = Depends(get_db)):
    """获取游戏详情"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    return GameResponse(
        id=game.id,
        title=game.title,
        description=game.description,
        release_date=game.release_date.isoformat() if game.release_date else None,
        engine=game.engine,
        developer_id=game.developer_id,
        publisher_id=game.publisher_id,
        tags=[
            {"id": t.id, "name": t.name, "description": t.description}
            for t in game.tags
        ],
        platforms=[
            {"id": p.id, "name": p.name, "type": p.type}
            for p in game.platforms
        ]
    )


@router.put("/api/games/{game_id}")
async def update_game(game_id: str, game_data: GameCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新游戏信息（仅管理员可操作）"""
    require_admin(current_user.level)
    
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    update_kwargs = {
        "title": game_data.title,
    }
    if game_data.description is not None:
        update_kwargs["description"] = game_data.description
    if game_data.engine is not None:
        update_kwargs["engine"] = game_data.engine
    if game_data.release_date:
        update_kwargs["release_date"] = game_data.release_date
    if game_data.developer_id is not None:
        update_kwargs["developer_id"] = game_data.developer_id
    if game_data.publisher_id is not None:
        update_kwargs["publisher_id"] = game_data.publisher_id

    functions.update_game(db, game, **update_kwargs)
    return {"message": "游戏更新成功", "id": game_id}


@router.delete("/api/games/{game_id}")
async def delete_game(game_id: str, db: Session = Depends(get_db)):
    """删除游戏（级联删除关联数据）"""
    if not functions.delete_game(db, game_id):
        raise HTTPException(status_code=404, detail="游戏不存在")

    return {"message": "游戏删除成功"}


@router.get("/api/games/{game_id}/platforms")
async def get_game_platforms(game_id: str, db: Session = Depends(get_db)):
    """获取游戏关联的平台列表"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    
    return [
        {"id": p.id, "name": p.name, "type": p.type}
        for p in game.platforms
    ]


@router.put("/api/games/{game_id}/platforms")
async def update_game_platforms(
    game_id: str,
    platform_ids: List[str],
    db: Session = Depends(get_db),
    current_user = Depends(functions.get_current_user)
):
    """更新游戏关联的平台列表（仅管理员可操作）"""
    require_admin(current_user.level)
    
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    
    # 获取所有平台对象
    from sqlalchemy import select
    if platform_ids:
        stmt = select(models.Platform).where(models.Platform.id.in_(platform_ids))
        platforms = db.execute(stmt).scalars().all()
        platform_map = {p.id: p for p in platforms}
        
        # 检查所有平台ID是否有效
        for pid in platform_ids:
            if pid not in platform_map:
                raise HTTPException(status_code=400, detail=f"平台ID {pid} 不存在")
        
        game.platforms = list(platform_map.values())
    else:
        game.platforms = []
    
    db.commit()
    return {"message": "游戏关联平台更新成功", "game_id": game_id, "platforms": platform_ids}


@router.get("/api/games/{game_id}/tags")
async def get_game_tags(game_id: str, db: Session = Depends(get_db)):
    """获取游戏关联的标签列表"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    
    return [
        {"id": t.id, "name": t.name, "description": t.description}
        for t in game.tags
    ]


@router.put("/api/games/{game_id}/tags")
async def update_game_tags(
    game_id: str,
    tag_ids: List[str],
    db: Session = Depends(get_db),
    current_user = Depends(functions.get_current_user)
):
    """更新游戏关联的标签列表（仅管理员可操作）"""
    require_admin(current_user.level)
    
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    
    if tag_ids:
        stmt = select(models.Tag).where(models.Tag.id.in_(tag_ids))
        tags = db.execute(stmt).scalars().all()
        tag_map = {t.id: t for t in tags}
        
        for tid in tag_ids:
            if tid not in tag_map:
                raise HTTPException(status_code=400, detail=f"标签ID {tid} 不存在")
        
        game.tags = list(tag_map.values())
    else:
        game.tags = []
    
    db.commit()
    return {"message": "游戏关联标签更新成功", "game_id": game_id, "tags": tag_ids}


# ============================================================================

@router.post("/api/tags", response_model=TagResponse, status_code=201)
async def create_tag(tag_data: TagCreate, db: Session = Depends(get_db)):
    """创建新标签"""
    tag = functions.create_tag(
        db=db,
        name=tag_data.name,
        description=tag_data.description
    )

    return TagResponse(
        id=tag.id,
        name=tag.name,
        description=tag.description
    )


@router.get("/api/tags", response_model=List[TagResponse])
async def list_tags(db: Session = Depends(get_db)):
    """获取所有标签"""
    tags = functions.list_tags(db)
    return [
        TagResponse(
            id=t.id,
            name=t.name,
            description=t.description
        )
        for t in tags
    ]


# ============================================================================
# 开发商 API
# ============================================================================

@router.post("/api/developers", response_model=DeveloperResponse, status_code=201)
async def create_developer(dev_data: DeveloperCreate, db: Session = Depends(get_db)):
    """创建开发商"""
    developer = functions.create_developer(
        db=db,
        name=dev_data.name,
        country=dev_data.country,
        website=dev_data.website,
        description=dev_data.description
    )
    return DeveloperResponse(
        id=developer.id,
        name=developer.name,
        country=developer.country,
        website=developer.website
    )


@router.put("/api/developers/{developer_id}", response_model=DeveloperResponse)
async def update_developer(developer_id: str, dev_data: DeveloperCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新开发商信息（仅管理员可操作）"""
    require_admin(current_user.level)
    
    developer = functions.get_developer_by_id(db, developer_id)
    if not developer:
        raise HTTPException(status_code=404, detail="开发商不存在")
    
    update_kwargs = {}
    if dev_data.name is not None:
        update_kwargs["name"] = dev_data.name
    if dev_data.country is not None:
        update_kwargs["country"] = dev_data.country
    if dev_data.website is not None:
        update_kwargs["website"] = dev_data.website
    if dev_data.description is not None:
        update_kwargs["description"] = dev_data.description
    
    functions.update_developer(db, developer, **update_kwargs)
    
    return DeveloperResponse(
        id=developer.id,
        name=developer.name,
        country=developer.country,
        website=developer.website
    )


@router.get("/api/developers", response_model=List[DeveloperResponse])
async def list_developers(db: Session = Depends(get_db)):
    """获取开发商列表"""
    developers = functions.list_developers(db)
    return [
        DeveloperResponse(
            id=d.id,
            name=d.name,
            country=d.country,
            website=d.website
        )
        for d in developers
    ]


# ============================================================================
# 发行商 API
# ============================================================================

@router.post("/api/publishers", response_model=PublisherResponse, status_code=201)
async def create_publisher(pub_data: PublisherCreate, db: Session = Depends(get_db)):
    """创建发行商"""
    publisher = functions.create_publisher(
        db=db,
        name=pub_data.name,
        country=pub_data.country,
        website=pub_data.website,
        description=pub_data.description
    )
    return PublisherResponse(
        id=publisher.id,
        name=publisher.name,
        country=publisher.country,
        website=publisher.website
    )


@router.put("/api/publishers/{publisher_id}", response_model=PublisherResponse)
async def update_publisher(publisher_id: str, pub_data: PublisherCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新发行商信息（仅管理员可操作）"""
    require_admin(current_user.level)
    
    publisher = functions.get_publisher_by_id(db, publisher_id)
    if not publisher:
        raise HTTPException(status_code=404, detail="发行商不存在")
    
    update_kwargs = {}
    if pub_data.name is not None:
        update_kwargs["name"] = pub_data.name
    if pub_data.country is not None:
        update_kwargs["country"] = pub_data.country
    if pub_data.website is not None:
        update_kwargs["website"] = pub_data.website
    if pub_data.description is not None:
        update_kwargs["description"] = pub_data.description
    
    functions.update_publisher(db, publisher, **update_kwargs)
    
    return PublisherResponse(
        id=publisher.id,
        name=publisher.name,
        country=publisher.country,
        website=publisher.website
    )


@router.get("/api/publishers", response_model=List[PublisherResponse])
async def list_publishers(db: Session = Depends(get_db)):
    """获取发行商列表"""
    publishers = functions.list_publishers(db)
    return [
        PublisherResponse(
            id=p.id,
            name=p.name,
            country=p.country,
            website=p.website
        )
        for p in publishers
    ]


# ============================================================================
# 平台 API
# ============================================================================

@router.post("/api/platforms", response_model=PlatformResponse, status_code=201)
async def create_platform(plat_data: PlatformCreate, db: Session = Depends(get_db)):
    """创建平台"""
    platform = functions.create_platform(
        db=db,
        name=plat_data.name,
        ptype=plat_data.ptype,
        description=plat_data.description
    )
    return PlatformResponse(
        id=platform.id,
        name=platform.name,
        ptype=platform.type
    )


@router.get("/api/platforms", response_model=List[PlatformResponse])
async def list_platforms(db: Session = Depends(get_db)):
    """获取平台列表"""
    platforms = functions.list_platforms(db)
    return [
        PlatformResponse(
            id=p.id,
            name=p.name,
            ptype=p.type
        )
        for p in platforms
    ]