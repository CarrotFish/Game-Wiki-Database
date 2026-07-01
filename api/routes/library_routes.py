"""
用户库路由 - 用户游戏库管理 API
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List, Optional
import models
import functions
from services.response_service import serialize_library_entry
from api.schemas import LibraryEntryCreate, LibraryEntryResponse

router = APIRouter(tags=["用户库管理"])


def get_db():
    """获取数据库会话的依赖函数"""
    from models import Session
    session = Session()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
# 用户游戏库 API（核心功能）
# ============================================================================

@router.post("/api/library", response_model=LibraryEntryResponse, status_code=201)
async def add_to_library(entry_data: LibraryEntryCreate, db: Session = Depends(get_db)):
    """
    将游戏添加到用户个人库
    
    功能：
    - 如果条目已存在，则更新状态、评分和评测
    - 如果不存在，则创建新条目
    """
    # 验证用户是否存在
    user = functions.get_user_by_id(db, entry_data.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    # 验证游戏是否存在
    game = functions.get_game_by_id(db, entry_data.game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    # 检查条目是否已存在
    existing = functions.get_library_entry(db, entry_data.user_id, entry_data.game_id)

    if existing:
        # 更新现有条目
        # 收集所有需要更新的字段
        update_kwargs = {}
        
        if entry_data.status is not None:
            update_kwargs['status'] = entry_data.status
        
        if entry_data.rating is not None:
            if entry_data.rating < 1 or entry_data.rating > 5:
                raise HTTPException(status_code=400, detail="评分必须在 1-5 之间")
            update_kwargs['rating'] = entry_data.rating
        
        if entry_data.review is not None:
            update_kwargs['review'] = entry_data.review
        
        # 如果有需要更新的字段，则调用更新函数
        if update_kwargs:
            functions.update_library_entry(db, existing, **update_kwargs)
        
        return LibraryEntryResponse(**serialize_library_entry(existing))
    else:
        # 创建新条目
        new_entry = functions.add_to_library(
            db=db,
            user_id=entry_data.user_id,
            game_id=entry_data.game_id,
            status=entry_data.status or "想玩",
            rating=entry_data.rating,
            review=entry_data.review
        )
        return LibraryEntryResponse(**serialize_library_entry(new_entry))


@router.get("/api/library/{user_id}", response_model=List[LibraryEntryResponse])
async def get_user_library(
    user_id: str,
    status: Optional[str] = Query(None, description="按状态过滤"),
    db: Session = Depends(get_db)
):
    """获取用户的个人游戏库"""
    user = functions.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    entries = functions.get_user_library(db, user_id, status)
    return [LibraryEntryResponse(**serialize_library_entry(e)) for e in entries]


@router.get("/api/library/{user_id}/{game_id}", response_model=LibraryEntryResponse)
async def get_library_entry(user_id: str, game_id: str, db: Session = Depends(get_db)):
    """获取用户在某游戏的记录"""
    entry = functions.get_library_entry(db, user_id, game_id)

    if not entry:
        raise HTTPException(status_code=404, detail="游戏库条目不存在")

    return LibraryEntryResponse(**serialize_library_entry(entry))


@router.delete("/api/library/{user_id}/{game_id}")
async def remove_from_library(user_id: str, game_id: str, db: Session = Depends(get_db)):
    """从用户游戏库中移除游戏"""
    if not functions.remove_from_library(db, user_id, game_id):
        raise HTTPException(status_code=404, detail="游戏库条目不存在")

    return {"message": "已从游戏库中移除"}