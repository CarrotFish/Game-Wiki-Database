"""
游戏百科系统 - FastAPI 后端应用

提供 RESTful API 接口：
- 游戏 CRUD
- 用户管理
- 用户游戏库管理
- 标签管理
- 角色/剧情/结局查询
"""

from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from contextlib import asynccontextmanager
import models
import functions
from services.auth_service import create_access_token, SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from api.routes import api_router

# ============================================================================
# FastAPI 应用初始化
# ============================================================================

app = FastAPI(
    title="游戏百科系统 API",
    description="游戏百科与玩家进度管理系统",
    version="1.0.0"
)

# 配置 CORS 中间件 - 允许前端跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# JWT 认证配置
# ============================================================================

# OAuth2 密码 bearer 认证
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# 导入用户等级常量
from services.auth_service import UserLevel


# ============================================================================
# 数据库会话依赖
# ============================================================================

def get_db():
    """
    获取数据库会话的依赖函数
    FastAPI 会在请求结束后自动关闭会话
    支持事务自动回滚：如果请求过程中抛出异常，会自动 rollback
    """
    session = models.Session()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ============================================================================
# JWT 用户依赖
# ============================================================================

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """获取当前登录用户（依赖）
    
    从 JWT token 中解析用户ID，并返回对应用户对象。
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="未提供有效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = functions.get_user_by_id(db, user_id)
    if user is None:
        raise credentials_exception
    return user


async def require_admin(current_user: models.User = Depends(get_current_user)):
    """管理员权限检查依赖
    
    只有管理员用户（level >= ADMIN）才能执行管理操作。
    普通用户尝试执行管理操作时将收到 403 Forbidden 错误。
    """
    if current_user.level < UserLevel.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限才能执行此操作"
        )
    return current_user


# ============================================================================
# 应用生命周期管理（使用 lifespan 替代已弃用的 on_event）
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理器
    替代已弃用的 @app.on_event("startup") 和 @app.on_event("shutdown")
    参考: https://fastapi.tiangolo.com/advanced/events/
    """
    # startup: 应用启动时执行
    models.init_db()
    print("数据库表已创建/检查完成")
    
    # 自动创建默认管理员用户（如果不存在）
    session = models.Session()
    try:
        # 检查是否已有用户
        admin_user = session.query(models.User).filter(models.User.nickname == "管理员").first()
        if not admin_user:
            # 创建默认管理员用户
            # 密码为 "admin123"
            from services.auth_service import hash_password as _hash_pw
            admin_user = models.User(
                nickname="管理员",
                password=_hash_pw("admin123"),
                email="admin@wiki-game.com",
                level=100,
                description="系统管理员"
            )
            session.add(admin_user)
            session.commit()
            print(f"已创建默认管理员用户: admin / admin123 (ID: {admin_user.id})")
        else:
            print(f"管理员用户已存在: {admin_user.nickname}")
    except Exception as e:
        session.rollback()
        print(f"创建管理员用户失败: {e}")
    finally:
        session.close()
    
    # 自动填充种子数据（如果数据库为空）
    try:
        existing_devs = session.query(models.Developer).count()
        if existing_devs == 0:
            # 直接导入并执行种子数据填充函数
            from api.routes.seed_routes import _seed_data_internal
            result = _seed_data_internal(session)
            if result and isinstance(result, dict):
                print(f"自动填充种子数据完成: {result.get('message', '未知')}")
    except Exception as e:
        print(f"检查/填充种子数据失败: {e}")
    
    yield
    # shutdown: 应用关闭时执行（可选）


# ============================================================================
# 注册路由
# ============================================================================

# 配置应用生命周期
app.router.lifespan_context = lifespan

# 注册所有 API 路由
app.include_router(api_router)

# ============================================================================
# 静态文件服务
# ============================================================================

# 创建 templates 目录（如果不存在）
templates_dir = "templates"
os.makedirs(templates_dir, exist_ok=True)

# 挂载静态文件目录
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return {"message": "游戏百科系统 API", "version": "1.0.0"}


# ============================================================================
# 入口
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)