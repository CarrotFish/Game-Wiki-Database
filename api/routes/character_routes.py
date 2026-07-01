"""
角色路由 - 角色、声优、游戏角色关联、剧情路线、结局相关 API
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select, text
from typing import List, Optional
import json
import models
import functions
from services.auth_service import require_admin
from api.schemas import (
    CharacterCreate, CharacterResponse, CharacterDetailResponse, CharacterRelationCreate, CharacterRelationResponse,
    VoiceActorCreate, VoiceActorResponse,
    GameCharacterCreate, GameCharacterResponse,
    RouteCreate, RouteResponse, EndingCreate, EndingResponse,
    RouteTreeNode, UserProgressCreate, UserProgressResponse
)

router = APIRouter(tags=["角色与剧情"])


def get_db():
    """获取数据库会话的依赖函数"""
    from models import Session
    session = Session()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
# 角色 API
# ============================================================================

@router.get("/api/characters", response_model=List[CharacterDetailResponse])
async def list_all_characters(db: Session = Depends(get_db)):
    """获取所有角色列表（不依赖游戏）"""
    characters = db.query(models.Character).all()
    result = []
    for c in characters:
        outgoing = functions.get_character_outgoing_relations(db, c.id)
        incoming = functions.get_character_incoming_relations(db, c.id)
        
        voice_actor_name = c.voice_actor.name if c.voice_actor else None
        
        # 构建 outgoing_relations
        outgoing_relations_list = []
        for r in outgoing:
            related_char = db.query(models.Character).filter(models.Character.id == r.related_character_id).first()
            outgoing_relations_list.append({
                'related_character_id': r.related_character_id,
                'relation_type': r.relation_type,
                'related_character_name': related_char.name if related_char else None
            })
        
        # 构建 incoming_relations
        incoming_relations_list = []
        for r in incoming:
            from_char = db.query(models.Character).filter(models.Character.id == r.character_id).first()
            incoming_relations_list.append({
                'character_id': r.character_id,
                'relation_type': r.relation_type,
                'character_name': from_char.name if from_char else None
            })
        
        # 获取关联的游戏列表
        all_game_chars = db.query(models.GameCharacter).filter(
            models.GameCharacter.character_id == c.id
        ).all()
        associated_games = []
        for agc in all_game_chars:
            game_obj = functions.get_game_by_id(db, agc.game_id)
            if game_obj:
                associated_games.append({
                    'id': agc.game_id,
                    'title': game_obj.title,
                    'role_type': agc.role_type
                })
        
        # 获取角色的属性标签
        character_tags = [
            {"id": tag.id, "name": tag.name, "description": tag.description, "category": tag.category}
            for tag in c.tags
        ]
        
        result.append(CharacterDetailResponse(
            id=c.id,
            name=c.name,
            name_jp=None,
            age_range=c.age_range,
            gender=c.gender.value if isinstance(c.gender, models.Gender) else c.gender,
            voice_actor_id=c.voice_actor.id if c.voice_actor else None,
            voice_actor=voice_actor_name,
            is_player_char=c.is_player_char,
            description=c.bio,
            associated_games=associated_games,
            outgoing_relations=outgoing_relations_list,
            incoming_relations=incoming_relations_list,
            tags=character_tags
        ))
    return result


@router.post("/api/games/{game_id}/characters", response_model=CharacterDetailResponse, status_code=201)
async def create_character(game_id: str, char_data: CharacterCreate, db: Session = Depends(get_db)):
    """创建游戏角色"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    character = functions.create_character(
        db=db,
        name=char_data.name,
        gender=char_data.gender,
        age_range=char_data.age_range,
        voice_actor_id=char_data.voice_actor,
        is_player_char=char_data.is_player_char,
        bio=char_data.description
    )

    # 如果提供了 game_ids，创建游戏角色关联
    game_ids = getattr(char_data, 'game_ids', None)
    if game_ids:
        for gid in game_ids:
            functions.create_game_character(
                db=db,
                game_id=gid,
                character_id=character.id,
                role_type="主角" if char_data.is_player_char else "配角",
                is_main=char_data.is_player_char
            )

    # 获取关联的游戏列表
    game_chars = functions.get_game_characters(db, game_id) if hasattr(character, 'game_id') else []
    associated_games = []

    return CharacterDetailResponse(
        id=character.id,
        name=character.name,
        name_jp=None,
        age_range=character.age_range,
        gender=character.gender.value if isinstance(character.gender, models.Gender) else character.gender,
        voice_actor=character.voice_actor.name if character.voice_actor else None,
        is_player_char=character.is_player_char,
        description=character.bio,
        associated_games=associated_games,
        outgoing_relations=[],
        incoming_relations=[]
    )


@router.get("/api/games/{game_id}/characters", response_model=List[CharacterDetailResponse])
async def get_game_characters(game_id: str, db: Session = Depends(get_db)):
    """获取游戏角色列表（包含社交关系）"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    characters = functions.get_characters_by_game(db, game_id)
    result = []
    for c in characters:
        outgoing = functions.get_character_outgoing_relations(db, c.id)
        incoming = functions.get_character_incoming_relations(db, c.id)
        
        voice_actor_name = c.voice_actor.name if c.voice_actor else None
        
        # 构建 outgoing_relations，包含关联角色名称
        outgoing_relations_list = []
        for r in outgoing:
            related_char = db.query(models.Character).filter(models.Character.id == r.related_character_id).first()
            outgoing_relations_list.append({
                'related_character_id': r.related_character_id,
                'relation_type': r.relation_type,
                'related_character_name': related_char.name if related_char else None
            })
        
        # 构建 incoming_relations，包含发起者角色名称
        incoming_relations_list = []
        for r in incoming:
            from_char = db.query(models.Character).filter(models.Character.id == r.character_id).first()
            incoming_relations_list.append({
                'character_id': r.character_id,
                'relation_type': r.relation_type,
                'character_name': from_char.name if from_char else None
            })
        
        # 获取该角色在当前游戏中的 role_type
        gc = functions.get_game_character(db, game_id, c.id)
        role_type = gc.role_type if gc else None
        
        # 获取关联的游戏列表
        all_game_chars = db.query(models.GameCharacter).filter(
            models.GameCharacter.character_id == c.id
        ).all()
        associated_games = []
        for agc in all_game_chars:
            game_obj = functions.get_game_by_id(db, agc.game_id)
            if game_obj:
                associated_games.append({
                    'id': agc.game_id,
                    'title': game_obj.title,
                    'role_type': agc.role_type
                })
        
        result.append(CharacterDetailResponse(
            id=c.id,
            name=c.name,
            name_jp=None,
            age_range=c.age_range,
            gender=c.gender.value if isinstance(c.gender, models.Gender) else c.gender,
            voice_actor_id=c.voice_actor.id if c.voice_actor else None,
            voice_actor=voice_actor_name,
            is_player_char=c.is_player_char,
            description=c.bio,
            associated_games=associated_games,
            role_type=role_type,
            outgoing_relations=outgoing_relations_list,
            incoming_relations=incoming_relations_list
        ))
    return result


@router.put("/api/characters/{character_id}", response_model=CharacterDetailResponse)
async def update_character(character_id: str, char_data: CharacterCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新角色信息（仅管理员可操作）"""
    require_admin(current_user.level)
    
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    update_kwargs = {}
    if char_data.name is not None:
        update_kwargs["name"] = char_data.name
    if char_data.gender is not None:
        update_kwargs["gender"] = char_data.gender
    if char_data.age_range is not None:
        update_kwargs["age_range"] = char_data.age_range
    if char_data.voice_actor is not None:
        update_kwargs["voice_actor_id"] = char_data.voice_actor
    if char_data.description is not None:
        update_kwargs["bio"] = char_data.description
    if char_data.is_player_char is not None:
        update_kwargs["is_player_char"] = char_data.is_player_char
    # 角色和游戏的多对多关系通过 game_ids 字段处理
    game_ids = getattr(char_data, 'game_ids', None)
    
    functions.update_character(db, character, **update_kwargs)
    
    outgoing = functions.get_character_outgoing_relations(db, character_id)
    incoming = functions.get_character_incoming_relations(db, character_id)
    voice_actor_name = character.voice_actor.name if character.voice_actor else None
    
    # 构建 outgoing_relations，包含关联角色名称
    outgoing_relations_list = []
    for r in outgoing:
        related_char = db.query(models.Character).filter(models.Character.id == r.related_character_id).first()
        outgoing_relations_list.append({
            'related_character_id': r.related_character_id,
            'relation_type': r.relation_type,
            'related_character_name': related_char.name if related_char else None
        })
    
    # 构建 incoming_relations，包含发起者角色名称
    incoming_relations_list = []
    for r in incoming:
        from_char = db.query(models.Character).filter(models.Character.id == r.character_id).first()
        incoming_relations_list.append({
            'character_id': r.character_id,
            'relation_type': r.relation_type,
            'character_name': from_char.name if from_char else None
        })
    
    # 获取关联的游戏列表
    all_game_chars = db.query(models.GameCharacter).filter(
        models.GameCharacter.character_id == character.id
    ).all()
    associated_games = []
    for agc in all_game_chars:
        game_obj = functions.get_game_by_id(db, agc.game_id)
        if game_obj:
            associated_games.append({
                'id': agc.game_id,
                'title': game_obj.title,
                'role_type': agc.role_type
            })
    
    return CharacterDetailResponse(
        id=character.id,
        name=character.name,
        name_jp=None,
        age_range=character.age_range,
        gender=character.gender.value if isinstance(character.gender, models.Gender) else character.gender,
        voice_actor_id=character.voice_actor.id if character.voice_actor else None,
        voice_actor=voice_actor_name,
        is_player_char=character.is_player_char,
        description=character.bio,
        associated_games=associated_games,
        role_type=None,
        outgoing_relations=outgoing_relations_list,
        incoming_relations=incoming_relations_list
    )


@router.get("/api/characters/{character_id}", response_model=CharacterDetailResponse)
async def get_character(character_id: str, db: Session = Depends(get_db)):
    """获取单个角色详情"""
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")

    outgoing = functions.get_character_outgoing_relations(db, character_id)
    incoming = functions.get_character_incoming_relations(db, character_id)

    voice_actor_name = character.voice_actor.name if character.voice_actor else None

    # 构建 outgoing_relations，包含关联角色名称
    outgoing_relations_list = []
    for r in outgoing:
        related_char = db.query(models.Character).filter(models.Character.id == r.related_character_id).first()
        outgoing_relations_list.append({
            'related_character_id': r.related_character_id,
            'relation_type': r.relation_type,
            'related_character_name': related_char.name if related_char else None
        })
    
    # 构建 incoming_relations，包含发起者角色名称
    incoming_relations_list = []
    for r in incoming:
        from_char = db.query(models.Character).filter(models.Character.id == r.character_id).first()
        incoming_relations_list.append({
            'character_id': r.character_id,
            'relation_type': r.relation_type,
            'character_name': from_char.name if from_char else None
        })
    
    # 获取关联的游戏列表
    all_game_chars = db.query(models.GameCharacter).filter(
        models.GameCharacter.character_id == character.id
    ).all()
    associated_games = []
    for agc in all_game_chars:
        game_obj = functions.get_game_by_id(db, agc.game_id)
        if game_obj:
            associated_games.append({
                'id': agc.game_id,
                'title': game_obj.title,
                'role_type': agc.role_type
            })
    
    return CharacterDetailResponse(
        id=character.id,
        name=character.name,
        name_jp=None,
        age_range=character.age_range,
        gender=character.gender.value if isinstance(character.gender, models.Gender) else character.gender,
        voice_actor_id=character.voice_actor.id if character.voice_actor else None,
        voice_actor=voice_actor_name,
        is_player_char=character.is_player_char,
        description=character.bio,
        associated_games=associated_games,
        outgoing_relations=outgoing_relations_list,
        incoming_relations=incoming_relations_list
    )


@router.post("/api/characters/{character_id}/relations", response_model=CharacterRelationResponse, status_code=201)
async def add_character_relation(character_id: str, rel_data: CharacterRelationCreate, db: Session = Depends(get_db)):
    """添加角色社交关系"""
    char1 = functions.get_character_by_id(db, rel_data.character_id)
    if not char1:
        raise HTTPException(status_code=404, detail="发起角色不存在")
    
    char2 = functions.get_character_by_id(db, rel_data.related_character_id)
    if not char2:
        raise HTTPException(status_code=404, detail="目标角色不存在")
    
    # 检查关系是否已存在
    stmt = select(models.character_relations).where(
        models.character_relations.c.character_id == rel_data.character_id,
        models.character_relations.c.related_character_id == rel_data.related_character_id
    )
    existing = db.execute(stmt).first()
    
    if existing:
        db.execute(text(
            "UPDATE character_relations SET relation_type = :rt WHERE character_id = :cid AND related_character_id = :rid"
        ), {
            "rt": rel_data.relation_type,
            "cid": rel_data.character_id,
            "rid": rel_data.related_character_id
        })
        db.commit()
        db.refresh(existing)
        return CharacterRelationResponse(
            character_id=existing.character_id,
            related_character_id=existing.related_character_id,
            relation_type=existing.relation_type
        )
    
    functions.add_character_relation(
        db=db,
        character_id=rel_data.character_id,
        related_character_id=rel_data.related_character_id,
        relation_type=rel_data.relation_type
    )
    
    return CharacterRelationResponse(
        character_id=rel_data.character_id,
        related_character_id=rel_data.related_character_id,
        relation_type=rel_data.relation_type
    )


@router.delete("/api/characters/{character_id}/relations/{related_character_id}")
async def remove_character_relation(character_id: str, related_character_id: str, db: Session = Depends(get_db)):
    """删除角色社交关系"""
    if not functions.remove_character_relation(db, character_id, related_character_id):
        raise HTTPException(status_code=404, detail="关系不存在")
    
    return {"message": "关系已删除"}


@router.get("/api/characters/{character_id}/relations", response_model=List[CharacterRelationResponse])
async def get_character_relations(character_id: str, db: Session = Depends(get_db)):
    """获取角色的所有社交关系"""
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    relations = functions.get_character_relations(db, character_id)
    
    return [
        CharacterRelationResponse(
            character_id=r.character_id,
            related_character_id=r.related_character_id,
            relation_type=r.relation_type
        )
        for r in relations
    ]


# ============================================================================
# 声优 API
# ============================================================================

@router.post("/api/voice-actors", response_model=VoiceActorResponse, status_code=201)
async def create_voice_actor(va_data: VoiceActorCreate, db: Session = Depends(get_db)):
    """创建声优"""
    voice_actor = functions.create_voice_actor(
        db=db,
        name=va_data.name,
        name_jp=va_data.name_jp,
        gender=va_data.gender,
        birthday=va_data.birthday,
        birthplace=va_data.birthplace,
        biography=va_data.biography,
        website=va_data.website
    )
    return VoiceActorResponse(
        id=voice_actor.id,
        name=voice_actor.name,
        name_jp=voice_actor.name_jp,
        gender=voice_actor.gender.value if isinstance(voice_actor.gender, models.Gender) else voice_actor.gender,
        birthday=voice_actor.birthday.isoformat() if voice_actor.birthday else None,
        birthplace=voice_actor.birthplace,
        biography=voice_actor.biography,
        website=voice_actor.website
    )


@router.put("/api/voice-actors/{voice_actor_id}", response_model=VoiceActorResponse)
async def update_voice_actor(voice_actor_id: str, va_data: VoiceActorCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新声优信息（仅管理员可操作）"""
    require_admin(current_user.level)
    
    voice_actor = functions.get_voice_actor_by_id(db, voice_actor_id)
    if not voice_actor:
        raise HTTPException(status_code=404, detail="声优不存在")
    
    update_kwargs = {}
    if va_data.name is not None:
        update_kwargs["name"] = va_data.name
    if va_data.name_jp is not None:
        update_kwargs["name_jp"] = va_data.name_jp
    if va_data.gender is not None:
        update_kwargs["gender"] = va_data.gender
    if va_data.birthday is not None:
        update_kwargs["birthday"] = va_data.birthday
    if va_data.birthplace is not None:
        update_kwargs["birthplace"] = va_data.birthplace
    if va_data.biography is not None:
        update_kwargs["biography"] = va_data.biography
    if va_data.website is not None:
        update_kwargs["website"] = va_data.website
    
    functions.update_voice_actor(db, voice_actor, **update_kwargs)
    
    return VoiceActorResponse(
        id=voice_actor.id,
        name=voice_actor.name,
        name_jp=voice_actor.name_jp,
        gender=voice_actor.gender.value if isinstance(voice_actor.gender, models.Gender) else voice_actor.gender,
        birthday=voice_actor.birthday.isoformat() if voice_actor.birthday else None,
        birthplace=voice_actor.birthplace,
        biography=voice_actor.biography,
        website=voice_actor.website
    )


@router.get("/api/voice-actors", response_model=List[VoiceActorResponse])
async def list_voice_actors(db: Session = Depends(get_db)):
    """获取声优列表"""
    voice_actors = functions.list_voice_actors(db)
    return [
        VoiceActorResponse(
            id=va.id,
            name=va.name,
            name_jp=va.name_jp,
            gender=va.gender.value if isinstance(va.gender, models.Gender) else va.gender,
            birthday=va.birthday.isoformat() if va.birthday else None,
            birthplace=va.birthplace,
            biography=va.biography,
            website=va.website
        )
        for va in voice_actors
    ]


# ============================================================================
# 游戏角色关联 API
# ============================================================================

@router.get("/api/games/{game_id}/game-characters", response_model=List[GameCharacterResponse])
async def get_game_character_associations(game_id: str, db: Session = Depends(get_db)):
    """获取游戏中的角色关联列表"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    game_chars = functions.get_game_characters(db, game_id)

    result = []
    for gc in game_chars:
        unlock_cond = gc.unlock_condition
        if isinstance(unlock_cond, str) and unlock_cond:
            try:
                unlock_cond = json.loads(unlock_cond)
            except (json.JSONDecodeError, TypeError):
                unlock_cond = None
        
        result.append(GameCharacterResponse(
            game_id=gc.game_id,
            character_id=gc.character_id,
            role_type=gc.role_type,
            is_main=gc.is_main,
            unlock_condition=unlock_cond,
            appearance=gc.appearance
        ))
    return result


@router.post("/api/games/{game_id}/game-characters", response_model=GameCharacterResponse, status_code=201)
async def add_game_character(game_id: str, gc_data: GameCharacterCreate, db: Session = Depends(get_db)):
    """添加游戏角色关联"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    character = functions.get_character_by_id(db, gc_data.character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")

    existing = functions.get_game_character(db, game_id, gc_data.character_id)

    if existing:
        functions.update_game_character(db, existing,
            role_type=gc_data.role_type,
            is_main=gc_data.is_main,
            unlock_condition=gc_data.unlock_condition,
            appearance=gc_data.appearance
        )
        return GameCharacterResponse(
            game_id=existing.game_id,
            character_id=existing.character_id,
            role_type=existing.role_type,
            is_main=existing.is_main,
            unlock_condition=existing.unlock_condition,
            appearance=existing.appearance
        )

    new_gc = functions.create_game_character(
        db=db,
        game_id=game_id,
        character_id=gc_data.character_id,
        role_type=gc_data.role_type,
        is_main=gc_data.is_main,
        unlock_condition=gc_data.unlock_condition,
        appearance=gc_data.appearance
    )

    return GameCharacterResponse(
        game_id=new_gc.game_id,
        character_id=new_gc.character_id,
        role_type=new_gc.role_type,
        is_main=new_gc.is_main,
        unlock_condition=new_gc.unlock_condition,
        appearance=new_gc.appearance
    )


# ============================================================================
# 剧情路线 API
# ============================================================================

@router.post("/api/games/{game_id}/routes", response_model=RouteResponse, status_code=201)
async def create_route(game_id: str, route_data: RouteCreate, db: Session = Depends(get_db)):
    """创建剧情路线"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    route = functions.create_route(
        db=db,
        name=route_data.name,
        game_id=game_id,
        description=route_data.description,
        is_hidden=route_data.is_hidden,
        parent_route_id=route_data.parent_route_id,
        character_id=route_data.character_id
    )

    return RouteResponse(
        id=route.id,
        name=route.name,
        description=route.description,
        is_hidden=route.is_hidden,
        game_id=route.game_id,
        parent_route_id=route.parent_route_id,
        character_id=route.character_id
    )


@router.put("/api/routes/{route_id}", response_model=RouteResponse)
async def update_route(route_id: str, route_data: RouteCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新剧情路线（仅管理员可操作）"""
    require_admin(current_user.level)
    
    route = functions.get_route_by_id(db, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="路线不存在")
    
    update_kwargs = {}
    if route_data.name is not None:
        update_kwargs["name"] = route_data.name
    if route_data.description is not None:
        update_kwargs["description"] = route_data.description
    if route_data.is_hidden is not None:
        update_kwargs["is_hidden"] = route_data.is_hidden
    if route_data.game_id is not None:
        update_kwargs["game_id"] = route_data.game_id
    if route_data.parent_route_id is not None:
        update_kwargs["parent_route_id"] = route_data.parent_route_id
    if route_data.character_id is not None:
        update_kwargs["character_id"] = route_data.character_id
    
    functions.update_route(db, route, **update_kwargs)
    
    return RouteResponse(
        id=route.id,
        name=route.name,
        description=route.description,
        is_hidden=route.is_hidden,
        game_id=route.game_id,
        parent_route_id=route.parent_route_id,
        character_id=route.character_id
    )


@router.get("/api/games/{game_id}/routes", response_model=List[RouteResponse])
async def get_game_routes(game_id: str, db: Session = Depends(get_db)):
    """获取游戏剧情路线"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    routes = functions.get_game_routes(db, game_id)
    return [
        RouteResponse(
            id=r.id,
            name=r.name,
            description=r.description,
            is_hidden=r.is_hidden,
            game_id=r.game_id,
            parent_route_id=r.parent_route_id,
            character_id=r.character_id
        )
        for r in routes
    ]


@router.get("/api/games/{game_id}/route-tree", response_model=List[RouteTreeNode])
async def get_game_route_tree(game_id: str, db: Session = Depends(get_db)):
    """获取游戏的剧情路线树（递归结构）"""
    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    routes = functions.get_game_routes(db, game_id)
    route_ids = [r.id for r in routes]
    endings = functions.get_endings_by_route_ids(db, route_ids)
    tree = functions.build_route_tree_with_endings(routes, endings, parent_id=None)
    return tree


# ============================================================================
# 结局 API
# ============================================================================

@router.post("/api/routes/{route_id}/endings", response_model=EndingResponse, status_code=201)
async def create_ending(route_id: str, ending_data: EndingCreate, db: Session = Depends(get_db)):
    """创建结局"""
    route = functions.get_route_by_id(db, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="路线不存在")

    ending = functions.create_ending(
        db=db,
        name=ending_data.name,
        ending_type=ending_data.ending_type,
        route_id=route_id,
        requirements=ending_data.requirements,
        description=ending_data.description
    )

    return EndingResponse(
        id=ending.id,
        name=ending.name,
        ending_type=ending.ending_type,
        requirements=ending.requirements,
        description=ending.description,
        route_id=ending.route_id
    )


@router.put("/api/endings/{ending_id}", response_model=EndingResponse)
async def update_ending(ending_id: str, ending_data: EndingCreate, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """更新结局信息（仅管理员可操作）"""
    require_admin(current_user.level)
    
    ending = functions.get_ending_by_id(db, ending_id)
    if not ending:
        raise HTTPException(status_code=404, detail="结局不存在")
    
    update_kwargs = {}
    if ending_data.name is not None:
        update_kwargs["name"] = ending_data.name
    if ending_data.ending_type is not None:
        update_kwargs["ending_type"] = ending_data.ending_type
    if ending_data.route_id is not None:
        update_kwargs["route_id"] = ending_data.route_id
    if ending_data.requirements is not None:
        update_kwargs["requirements"] = ending_data.requirements
    if ending_data.description is not None:
        update_kwargs["description"] = ending_data.description
    
    functions.update_ending(db, ending, **update_kwargs)
    
    return EndingResponse(
        id=ending.id,
        name=ending.name,
        ending_type=ending.ending_type,
        requirements=ending.requirements,
        description=ending.description,
        route_id=ending.route_id
    )


@router.get("/api/routes/{route_id}/endings", response_model=List[EndingResponse])
async def get_route_endings(route_id: str, db: Session = Depends(get_db)):
    """获取路线结局列表"""
    route = functions.get_route_by_id(db, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="路线不存在")

    endings = functions.get_route_endings(db, route_id)
    return [
        EndingResponse(
            id=e.id,
            name=e.name,
            ending_type=e.ending_type,
            requirements=e.requirements,
            description=e.description,
            route_id=e.route_id
        )
        for e in endings
    ]


# ============================================================================
# 角色属性标签 API
# ============================================================================

@router.post("/api/character-tags", response_model=dict, status_code=201)
async def create_character_tag(tag_data: dict = None, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """创建角色属性标签"""
    require_admin(current_user.level)
    
    if not tag_data:
        raise HTTPException(status_code=400, detail="标签数据不能为空")
    
    name = tag_data.get('name')
    if not name:
        raise HTTPException(status_code=400, detail="标签名称不能为空")
    
    # 检查是否已存在
    existing = db.query(models.CharacterTag).filter(models.CharacterTag.name == name).first()
    if existing:
        raise HTTPException(status_code=400, detail="标签已存在")
    
    tag = models.CharacterTag(
        name=name,
        description=tag_data.get('description', ''),
        category=tag_data.get('category', '其他'),
        usage_count=0
    )
    db.add(tag)
    db.commit()
    db.refresh(tag)
    
    return {
        "id": tag.id,
        "name": tag.name,
        "description": tag.description,
        "category": tag.category
    }


@router.get("/api/character-tags", response_model=List[dict])
async def list_character_tags(db: Session = Depends(get_db)):
    """获取所有角色属性标签"""
    tags = db.query(models.CharacterTag).all()
    return [
        {
            "id": tag.id,
            "name": tag.name,
            "description": tag.description,
            "category": tag.category
        }
        for tag in tags
    ]


@router.delete("/api/character-tags/{tag_id}")
async def delete_character_tag(tag_id: str, db: Session = Depends(get_db), current_user = Depends(functions.get_current_user)):
    """删除角色属性标签（仅管理员）"""
    require_admin(current_user.level)
    
    tag = db.query(models.CharacterTag).filter(models.CharacterTag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    db.delete(tag)
    db.commit()
    
    return {"message": "标签已删除"}


@router.post("/api/characters/{character_id}/tags/{tag_id}", response_model=dict)
async def add_character_tag(character_id: str, tag_id: str, db: Session = Depends(get_db)):
    """为角色添加属性标签"""
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    tag = db.query(models.CharacterTag).filter(models.CharacterTag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    # 检查是否已存在关联
    if tag in character.tags:
        return {"message": "标签已存在"}
    
    character.tags.append(tag)
    tag.usage_count = (tag.usage_count or 0) + 1
    db.commit()
    
    return {"message": "标签添加成功"}


@router.delete("/api/characters/{character_id}/tags/{tag_id}")
async def remove_character_tag(character_id: str, tag_id: str, db: Session = Depends(get_db)):
    """移除角色的属性标签"""
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    tag = db.query(models.CharacterTag).filter(models.CharacterTag.id == tag_id).first()
    if not tag:
        raise HTTPException(status_code=404, detail="标签不存在")
    
    if tag in character.tags:
        character.tags.remove(tag)
        tag.usage_count = max(0, (tag.usage_count or 0) - 1)
        db.commit()
    
    return {"message": "标签已移除"}


@router.get("/api/characters/{character_id}/tags")
async def get_character_tags(character_id: str, db: Session = Depends(get_db)):
    """获取角色关联的属性标签列表"""
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    return [
        {"id": tag.id, "name": tag.name, "description": tag.description, "category": tag.category}
        for tag in character.tags
    ]


@router.put("/api/characters/{character_id}/tags")
async def update_character_tags(
    character_id: str,
    tag_ids: List[str],
    db: Session = Depends(get_db),
    current_user = Depends(functions.get_current_user)
):
    """更新角色关联的属性标签列表（仅管理员可操作）"""
    require_admin(current_user.level)
    
    character = functions.get_character_by_id(db, character_id)
    if not character:
        raise HTTPException(status_code=404, detail="角色不存在")
    
    if tag_ids:
        stmt = select(models.CharacterTag).where(models.CharacterTag.id.in_(tag_ids))
        tags = db.execute(stmt).scalars().all()
        tag_map = {t.id: t for t in tags}
        
        for tid in tag_ids:
            if tid not in tag_map:
                raise HTTPException(status_code=400, detail=f"标签ID {tid} 不存在")
        
        character.tags = list(tag_map.values())
    else:
        character.tags = []
    
    db.commit()
    return {"message": "角色关联标签更新成功", "character_id": character_id, "tags": tag_ids}


# ============================================================================
# 用户进度 API
# ============================================================================

@router.get("/api/games/{game_id}/user-progress/{user_id}", response_model=UserProgressResponse)
async def get_user_progress(game_id: str, user_id: str, db: Session = Depends(get_db)):
    """获取用户在某款游戏的进度"""
    progress = functions.get_user_progress(db, user_id, game_id)

    if not progress:
        raise HTTPException(status_code=404, detail="进度记录不存在")

    return UserProgressResponse(
        id=progress.id,
        user_id=progress.user_id,
        game_id=progress.game_id,
        current_route_id=progress.current_route_id,
        unlocked_tags=progress.unlocked_tags,
        progress_data=progress.progress_data,
        last_updated=progress.last_updated.isoformat() if progress.last_updated else None
    )


@router.post("/api/games/{game_id}/user-progress", response_model=UserProgressResponse, status_code=201)
async def create_or_update_user_progress(game_id: str, progress_data: UserProgressCreate, db: Session = Depends(get_db)):
    """创建或更新用户游戏进度"""
    user = functions.get_user_by_id(db, progress_data.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    game = functions.get_game_by_id(db, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")

    if game_id != progress_data.game_id:
        raise HTTPException(status_code=400, detail="游戏ID不匹配")

    existing = functions.get_user_progress(db, progress_data.user_id, game_id)

    if existing:
        functions.update_user_progress(
            db, existing,
            current_route_id=progress_data.current_route_id,
            unlocked_tags=progress_data.unlocked_tags,
            progress_data=progress_data.progress_data
        )
        return UserProgressResponse(
            id=existing.id,
            user_id=existing.user_id,
            game_id=existing.game_id,
            current_route_id=existing.current_route_id,
            unlocked_tags=existing.unlocked_tags,
            progress_data=existing.progress_data,
            last_updated=existing.last_updated.isoformat() if existing.last_updated else None
        )

    new_progress = functions.create_user_progress(
        db=db,
        user_id=progress_data.user_id,
        game_id=game_id,
        current_route_id=progress_data.current_route_id,
        unlocked_tags=progress_data.unlocked_tags,
        progress_data=progress_data.progress_data
    )

    return UserProgressResponse(
        id=new_progress.id,
        user_id=new_progress.user_id,
        game_id=new_progress.game_id,
        current_route_id=new_progress.current_route_id,
        unlocked_tags=new_progress.unlocked_tags,
        progress_data=new_progress.progress_data,
        last_updated=new_progress.last_updated.isoformat() if new_progress.last_updated else None
    )