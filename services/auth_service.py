"""
认证服务 - 处理 JWT 令牌创建等认证相关逻辑
"""

from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
import hashlib

# JWT 配置
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7天

# 用户等级定义
class UserLevel:
    """用户等级常量"""
    NORMAL = 1      # 普通用户
    ADMIN = 100     # 管理员用户


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建 JWT 访问令牌
    
    Args:
        data: 令牌数据，应包含用户ID (sub)
        expires_delta: 过期时间增量
    
    返回:
        JWT 访问令牌字符串
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> dict:
    """解码 JWT 访问令牌
    
    Args:
        token: JWT 令牌字符串
    
    Returns:
        解码后的令牌数据字典
    
    Raises:
        HTTPException: 如果令牌无效
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效的认证凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise credentials_exception


def require_admin(current_user_level: int) -> bool:
    """检查用户等级是否满足管理员权限
    
    Args:
        current_user_level: 当前用户的等级
    
    Returns:
        True 如果是管理员
    
    Raises:
        HTTPException: 如果用户不是管理员 (403 Forbidden)
    """
    if current_user_level < UserLevel.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限才能执行此操作"
        )
    return True


def hash_password(password: str) -> str:
    """对密码进行哈希处理
    
    Args:
        password: 明文密码
    
    Returns:
        哈希后的密码字符串
    """
    # 使用 SHA-256 进行哈希（简单实现，生产环境建议使用 bcrypt）
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码是否匹配
    
    Args:
        plain_password: 明文密码
        hashed_password: 哈希后的密码
    
    Returns:
        密码是否匹配
    """
    return hash_password(plain_password) == hashed_password