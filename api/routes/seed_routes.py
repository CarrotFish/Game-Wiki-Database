"""
种子数据和系统路由 - 演示数据填充、健康检查等
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List
import os
import json
import models
import functions

router = APIRouter(tags=["系统"])


def get_db():
    """获取数据库会话的依赖函数"""
    from models import Session
    session = Session()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
# 内部种子数据填充函数（供 lifespan 和 API 路由共用）
# ============================================================================

def _seed_data_internal(db: Session):
    """
    内部种子数据填充函数
    可直接传入 Session 调用，供 lifespan 使用
    """
    result = {}

    # 检查是否已有数据（避免重复插入）
    existing_devs = db.query(models.Developer).count()
    if existing_devs > 0:
        return {"message": "演示数据已存在，跳过填充", "data": {}}

    # 1. 创建开发商 (developers)
    developers = []
    dev_data_list = [
        ("FAVORITE", "日本", "http://www.favo.co.jp/", 2004, "视觉小说开发商"),
        ("Frontwing", "日本", "http://frontwing.jp/", 1999, "美少女游戏开发商"),
        ("Type-Moon", "日本", "http://typemoon.com/", 2000, "知名视觉小说游戏开发商"),
    ]
    for name, country, website, founded, desc in dev_data_list:
        existing = db.query(models.Developer).filter(models.Developer.name == name).first()
        if existing:
            developers.append(existing)
            continue
        dev = functions.create_developer(
            db=db,
            name=name,
            country=country,
            website=website,
            description=desc,
            founded_year=founded
        )
        developers.append(dev)
    db.flush()
    result["developers"] = [d.name for d in developers]

    # 2. 创建发行商 (publishers)
    publishers = []
    pub_data_list = [
        ("FAVORITE", "日本", "http://www.favo.co.jp/", None),
        ("Prototype", "日本", "http://www.prot.co.jp/", None),
        ("Type-Moon", "日本", "http://typemoon.com/", None),
        ("KADOKAWA", "日本", "https://www.kadokawa.co.jp/", None),
    ]
    for name, country, website, parent_id in pub_data_list:
        pub = functions.create_publisher(
            db=db,
            name=name,
            country=country,
            website=website,
            parent_company_id=parent_id
        )
        publishers.append(pub)
    db.flush()
    result["publishers"] = [p.name for p in publishers]

    # 3. 创建标签 (tags)
    tags = []
    root_tag_data = [
        ("视觉小说", '["Visual Novel", "VN", "AVG"]', 3),
        ("奇幻", '["Fantasy", "魔幻"]', 2),
        ("科幻", '["Sci-Fi", "SF"]', 1),
        ("悬疑", '["Mystery", "推理"]', 1),
    ]
    for name, synonyms, usage_count in root_tag_data:
        tag = functions.create_tag(
            db=db,
            name=name,
            synonyms=json.loads(synonyms) if isinstance(synonyms, str) else synonyms,
            usage_count=usage_count
        )
        tags.append(tag)
    db.flush()
    
    result["tags"] = [t.name for t in tags]

    # 4. 创建平台 (platforms)
    platforms = []
    platform_data_list = [
        ("PC (Windows)", "PC", '["Windows 7", "Windows 10", "Windows 11"]', "个人电脑 Windows 平台"),
        ("PlayStation Vita", "主机", '["PS Vita OS"]', "索尼 PSV 掌机"),
        ("PlayStation 4", "主机", '["Orbis OS"]', "索尼 PS4 主机"),
        ("Nintendo Switch", "主机", '["Horizon OS"]', "任天堂 Switch 主机"),
    ]
    for name, ptype, os_list, desc in platform_data_list:
        platform = functions.create_platform(
            db=db,
            name=name,
            ptype=ptype,
            description=desc,
            os_list=json.loads(os_list) if isinstance(os_list, str) else os_list
        )
        platforms.append(platform)
    db.flush()
    result["platforms"] = [p.name for p in platforms]

    # 5. 创建声优 (voice_actors)
    voice_actors = []
    va_data_list = [
        ("遥空", "Yaku Sorala", "女", "1985-06-15", "日本东京都", "日本女性声优，擅长演奏少女角色"),
        ("铃木达央", "Suzuki Tatsuomi", "男", "1983-11-11", "日本千叶县", "日本男性声优"),
        ("田村由香里", "Tamura Yukari", "女", "1976-02-27", "日本香川县", "日本女性声优"),
        ("杉山纪彰", "Sugiyama Norio", "男", "1974-03-04", "日本东京都", "日本男性声优，代表作《Fate》卫宫士郎"),
        ("川澄绫子", "Kawasaki Ayako", "女", "1963-03-29", "日本东京都", "日本女性声优，代表作《Fate》Saber"),
        ("植田佳奈", "Ueda Kana", "女", "1972-05-12", "日本大阪府", "日本女性声优，代表作《Fate》远坂凛"),
    ]
    for va_name, va_name_jp, va_gender, va_birthday, va_birthplace, va_biography in va_data_list:
        va_obj = functions.create_voice_actor(
            db=db,
            name=va_name,
            name_jp=va_name_jp,
            gender=va_gender,
            birthday=va_birthday,
            birthplace=va_birthplace,
            biography=va_biography
        )
        voice_actors.append(va_obj)
    db.flush()
    result["voice_actors"] = [v.name for v in voice_actors]

    # 6. 创建游戏 (games)
    games = []
    dev_ids = {d.name: d.id for d in developers}
    pub_ids = {p.name: p.id for p in publishers}
    
    game_data_list = [
        ("星辰恋曲的白色永恒", "アストラエアの白き永遠", "2014-07-25", "FV", 1),
        ("ISLAND", "アイランド", "2016-04-28", "CatSystem2", 0),
        ("Fate/stay night", "フェイト/ステイナイト", "2004-01-30", "KiriKiza", 0),
    ]
    game_dev_pub = [
        ("FAVORITE", "FAVORITE"),
        ("Frontwing", "Prototype"),
        ("Type-Moon", "Type-Moon"),
    ]
    for (title, subtitle, release_str, engine, is_complete), (dev_name, pub_name) in zip(game_data_list, game_dev_pub):
        dev_id = dev_ids.get(dev_name)
        pub_id = pub_ids.get(pub_name)
        game = functions.create_game(
            db=db,
            title=title,
            subtitle=subtitle,
            release_date=release_str,
            engine=engine,
            is_complete=is_complete,
            developer_id=dev_id,
            publisher_id=pub_id
        )
        games.append(game)
    db.flush()
    result["games"] = [g.title for g in games]

    # 7. 给游戏添加标签
    games[0].tags.extend([tags[0], tags[1], tags[2]])
    games[1].tags.extend([tags[0], tags[1], tags[3]])
    games[2].tags.extend([tags[0], tags[2]])
    db.commit()

    # 8. 给游戏添加平台
    games[0].platforms.extend([platforms[0], platforms[1]])
    games[1].platforms.extend([platforms[0], platforms[2]])
    games[2].platforms.extend([platforms[0], platforms[1]])
    db.commit()

    # 9. 创建角色 (characters) - 角色和游戏的多对多关系通过 GameCharacter 表管理
    characters = []
    char_data_list = [
        ("榛名陆", "男", "青年", voice_actors[0].id, True, "代号\"钟禧\"的特使，拥有\"心灵感应\"的能力。"),
        ("雪雪", "女", "少女", voice_actors[1].id, False, "一直陪伴在主角身边的神秘少女，与白雪有关。"),
        ("三千界切那", "男", "青年", voice_actors[2].id, True, "失去记忆全裸漂流到浦岛的青年，自称来自未来。"),
        ("御原凛音", "女", "少女", voice_actors[3].id, False, "浦岛御原家的千金，过着昼夜颠倒的生活。"),
        ("卫宫士郎", "男", "青年", voice_actors[4].id, True, "见习魔术师，十年前冬木市火灾的唯一生还者。"),
        ("Saber", "女", "青年", voice_actors[5].id, False, "剑之骑士，与士郎缔结契约的从者。"),
        ("远坂凛", "女", "少女", None, False, "远坂家的正统继承人，成绩优秀的双马尾少女。"),
    ]
    for name, gender, age_range, va_id, is_player, bio in char_data_list:
        gender_enum = models.Gender.MALE if gender == "男" else models.Gender.FEMALE
        char = functions.create_character(
            db=db,
            name=name,
            gender=gender_enum,
            age_range=age_range,
            voice_actor_id=va_id,
            is_player_char=1 if is_player else 0,
            bio=bio
        )
        characters.append(char)
    db.flush()
    result["characters"] = [c.name for c in characters]

    # 10. 创建游戏角色关联
    game_characters_data = [
        (games[0].id, characters[0].id, "主角", 1, "{}", "默认出场"),
        (games[0].id, characters[1].id, "可攻略", 0, '{"require_route": "ALL_CLEAR"}', "默认出场"),
        (games[1].id, characters[2].id, "主角", 1, "{}", "默认出场"),
        (games[1].id, characters[3].id, "可攻略", 0, "{}", "默认出场"),
        (games[2].id, characters[4].id, "主角", 1, "{}", "默认出场"),
        (games[2].id, characters[5].id, "可攻略", 0, "{}", "默认出场"),
        (games[2].id, characters[6].id, "可攻略", 0, "{}", "默认出场"),
    ]
    for game_id, char_id, role_type, is_main, unlock_cond, appearance in game_characters_data:
        functions.create_game_character(
            db=db,
            game_id=game_id,
            character_id=char_id,
            role_type=role_type,
            is_main=is_main,
            unlock_condition=json.loads(unlock_cond) if unlock_cond != "{}" else None,
            appearance=appearance
        )
    db.flush()

    # 11. 创建角色关系
    character_relations_data = [
        (characters[4].id, characters[5].id, "御主与从者", games[2].id),
        (characters[4].id, characters[6].id, "同盟/同学", games[2].id),
        (characters[0].id, characters[1].id, "守护者", games[0].id),
    ]
    for char_a_id, char_b_id, rel_type, game_id in character_relations_data:
        functions.add_character_relation(
            db=db,
            character_id=char_a_id,
            related_character_id=char_b_id,
            relation_type=rel_type
        )

    # 12. 创建剧情路线
    routes = []
    # 格式: (name, game_id, is_hidden, is_main_route, parent_id, char_id)
    # is_main_route=True 表示这是顶级路线/主路线，用于画树形结构
    route_data_list = [
        ("星辰恋曲的白色永恒-共通线", games[0].id, False, True, None, None),
        ("雪雪线", games[0].id, True, False, None, characters[1].id),
        ("ISLAND-共通线", games[1].id, False, True, None, None),
        ("凛音线", games[1].id, False, False, None, characters[3].id),
        ("Never Island (真结局线)", games[1].id, True, False, None, None),
        ("Fate (Saber线)", games[2].id, False, True, None, None),
        ("Unlimited Blade Works (凛线)", games[2].id, False, False, None, None),
        ("Heaven's Feel (樱线)", games[2].id, True, False, None, None),
    ]
    for name, game_id, is_hidden, is_main_route, parent_id, char_id in route_data_list:
        route = functions.create_route(
            db=db,
            name=name,
            game_id=game_id,
            is_hidden=1 if is_hidden else 0,
            is_main_route=1 if is_main_route else 0,
            parent_route_id=parent_id,
            character_id=char_id
        )
        routes.append(route)
    db.flush()
    result["routes"] = [r.name for r in routes]

    # 13. 创建结局
    endings_data = [
        ("白之永远", "true_ending", '{"cleared_routes": ["all_heroines"]}', routes[1].id),
        ("凛音 Normal End", "normal_ending", '{"choices": {"Q1": "A", "Q2": "B"}}', routes[3].id),
        ("ISLAND 真结局", "true_ending", '{"cleared_routes": ["RT-202", "Karen", "Sara"]}', routes[4].id),
        ("梦的延续 (Fate True End)", "true_ending", "{}", routes[5].id),
        ("Brilliant Years (UBW True End)", "true_ending", '{"affection_rin": "high"}', routes[6].id),
        ("Sunny Day (UBW Good End)", "he", '{"affection_saber": "high"}', routes[6].id),
        ("道场 01 (Bad End 1)", "be", '{"choices": {"day3": "不参战"}}', routes[5].id),
    ]
    for name, etype, req, route_id in endings_data:
        functions.create_ending(
            db=db,
            name=name,
            ending_type=etype,
            route_id=route_id,
            requirements=json.loads(req) if req != "{}" else {}
        )
    db.flush()
    result["endings"] = [e.name for e in db.query(models.Ending).all()]

    # 14. 创建用户
    users = []
    user_data_list = [
        ("纯爱战士", "hash_123", "男", "chunai@test.com", 10, "av1.jpg", "只要是纯爱我都玩。"),
        ("型月厨", "hash_456", "女", "typemoon@test.com", 25, "av2.jpg", "赞美蘑菇。"),
    ]
    for nickname, password, gender, email, level, avatar, desc in user_data_list:
        gender_enum = models.Gender.MALE if gender == "男" else models.Gender.FEMALE
        user = functions.create_user(
            db=db,
            nickname=nickname,
            password=password,
            email=email,
            gender=gender_enum,
            level=level,
            avatar=avatar,
            description=desc
        )
        users.append(user)
    db.flush()
    result["users"] = [u.nickname for u in users]

    # 15. 创建用户游戏库
    library_entries = [
        (users[0].id, games[0].id, "已通关", 5, "雪雪的真结局太感人了，原画无敌！"),
        (users[0].id, games[1].id, "游玩中", 4, "刚推完凛音线，剧情设定的科幻感很足。"),
        (users[1].id, games[2].id, "已通关", 5, "跨越时代的经典，HF线永远的神。"),
    ]
    for uid, gid, status_val, rating, review in library_entries:
        functions.add_to_library(
            db=db,
            user_id=uid,
            game_id=gid,
            status=status_val,
            rating=rating,
            review=review
        )

    # 16. 创建用户进度
    progress_data = [
        (users[0].id, games[0].id, routes[1].id, '["CG_100%", "BGM_100%"]', "2024-05-20"),
        (users[0].id, games[1].id, routes[3].id, '["END_201"]', "2024-05-21"),
        (users[1].id, games[2].id, routes[7].id, '["ALL_ENDINGS_CLEARED"]', "2024-05-18"),
    ]
    for uid, gid, route_id, unlocked_tags, last_updated in progress_data:
        functions.create_user_progress(
            db=db,
            user_id=uid,
            game_id=gid,
            current_route_id=route_id,
            unlocked_tags=json.loads(unlocked_tags),
            progress_data={"last_played": last_updated}
        )

    db.commit()

    return {
        "message": "演示数据填充完成",
        "data": result
    }


# ============================================================================
# 前端页面
# ============================================================================

@router.get("/", response_class=HTMLResponse)
async def index():
    """返回前端页面"""
    with open('index.html', 'r', encoding='utf-8') as f:
        return f.read()


@router.get("/admin.html", response_class=HTMLResponse)
async def admin_page():
    """返回管理后台页面"""
    admin_html_path = "admin.html"
    if os.path.exists(admin_html_path):
        with open(admin_html_path, 'r', encoding='utf-8') as f:
            return f.read()
    raise HTTPException(status_code=404, detail="管理页面不存在")


# ============================================================================
# 数据种子（开发/演示用）
# ============================================================================

@router.post("/api/seeds")
async def seed_data(db: Session = Depends(get_db)):
    """
    填充演示数据（仅开发/测试使用）
    创建一些示例游戏、用户、标签等
    如果数据已存在则跳过
    """
    return _seed_data_internal(db)


# ============================================================================
# 健康检查
# ============================================================================

@router.get("/api/health")
async def health_check():
    """健康检查接口"""
    return {
        "status": "ok",
        "service": "游戏百科系统 API",
        "version": "1.0.0"
    }