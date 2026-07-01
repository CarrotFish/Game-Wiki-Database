"""
响应序列化服务 - 处理数据库对象到字典的转换
"""

from typing import Optional
import models


def serialize_user_response(user: models.User) -> dict:
    """序列化用户响应"""
    return {
        "id": user.id,
        "nickname": user.nickname,
        "email": user.email,
        "gender": user.gender.value if isinstance(user.gender, models.Gender) else user.gender,
        "level": user.level,
        "avatar": user.avatar,
        "description": user.description,
        "created_at": user.created_at.isoformat() if user.created_at else None
    }


def serialize_game_response(game: models.Game, include_details: bool = True) -> dict:
    """序列化游戏响应"""
    result = {
        "id": game.id,
        "title": game.title,
        "description": game.description,
        "release_date": game.release_date.isoformat() if game.release_date else None,
        "engine": game.engine,
        "developer_id": game.developer_id,
        "publisher_id": game.publisher_id,
    }
    if include_details:
        result["tags"] = [
            {"id": t.id, "name": t.name, "description": t.description}
            for t in game.tags
        ]
        result["platforms"] = [
            {"id": p.id, "name": p.name, "type": p.type}
            for p in game.platforms
        ]
    return result


def serialize_library_entry(entry: models.UserLibrary) -> dict:
    """序列化用户游戏库条目响应"""
    return {
        "user_id": entry.user_id,
        "game_id": entry.game_id,
        "status": entry.status.value if isinstance(entry.status, models.UserStatus) else entry.status,
        "rating": entry.rating,
        "review": entry.review,
        "last_updated": entry.last_updated.isoformat() if entry.last_updated else None
    }