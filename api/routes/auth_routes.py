"""
认证路由 - 用户注册、登录等认证相关 API
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import Optional
import models
import functions
from services.auth_service import create_access_token
from services.response_service import serialize_user_response
from api.schemas import UserCreate, LoginResponse, UserResponse

router = APIRouter(prefix="/api/auth", tags=["认证"])

# 导入 get_db 将在 main.py 中定义后通过依赖注入使用


def get_db():
    """获取数据库会话的依赖函数"""
    from models import Session
    session = Session()
    try:
        yield session
    finally:
        session.close()


async def get_current_user(token: str = Depends(OAuth2PasswordRequestForm), db: Session = Depends(get_db)):
    """获取当前登录用户（依赖）"""
    from jose import JWTError
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="未提供有效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # 简化版本，实际在 main.py 中使用 OAuth2PasswordBearer
        pass
    except JWTError:
        raise credentials_exception
    return None


@router.post("/register", response_model=LoginResponse)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """
    用户注册
    - 自动哈希密码
    - 返回 JWT token
    """
    # 检查邮箱是否已存在
    if functions.get_user_by_email(db, user_data.email):
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    # 检查昵称是否已存在
    if functions.get_user_by_nickname(db, user_data.nickname):
        raise HTTPException(status_code=400, detail="昵称已被使用")

    # 创建用户
    user = functions.create_user(
        db=db,
        nickname=user_data.nickname,
        password=user_data.password,
        email=user_data.email,
        gender=user_data.gender,
        description=user_data.description
    )

    # 生成 JWT token
    access_token = create_access_token(data={"sub": user.id})

    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(**serialize_user_response(user))
    )


@router.post("/login", response_model=LoginResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """
    用户登录
    - 通过邮箱/用户名 + 密码验证
    - 返回 JWT token
    """
    user = functions.verify_user_login(db, form_data.username, form_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="邮箱或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 生成 JWT token
    access_token = create_access_token(data={"sub": user.id})

    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(**serialize_user_response(user))
    )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: models.User = Depends(get_db)):
    """获取当前登录用户信息"""
    return UserResponse(**serialize_user_response(current_user))