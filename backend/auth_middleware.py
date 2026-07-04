from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional, List
import time
from datetime import datetime, timedelta
from collections import defaultdict
from functools import wraps
from auth_models import User
from auth_utils import jwt_manager, SecurityManager
from database import get_db
import logging

logger = logging.getLogger(__name__)

# Security scheme
security = HTTPBearer()

# Rate limiting storage (use Redis in production)
rate_limit_storage = defaultdict(list)

class RateLimiter:
    """Simple in-memory rate limiter. Use Redis for production."""
    
    @staticmethod
    def is_rate_limited(key: str, limit: int, window_seconds: int) -> bool:
        """Check if request is rate limited."""
        now = time.time()
        window_start = now - window_seconds
        
        # Clean old requests
        rate_limit_storage[key] = [
            timestamp for timestamp in rate_limit_storage[key]
            if timestamp > window_start
        ]
        
        # Check limit
        if len(rate_limit_storage[key]) >= limit:
            return True
        
        # Record this request
        rate_limit_storage[key].append(now)
        return False

def rate_limit(limit: int = 60, window: int = 60):
    """Rate limiting decorator."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request = kwargs.get("request")
            if request is None and args:
                request = next((arg for arg in args if isinstance(arg, Request)), None)

            if request is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Request object is required"
                )

            client_ip = request.client.host if request.client else "unknown"
            key = f"rate_limit:{client_ip}"

            if RateLimiter.is_rate_limited(key, limit, window):
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again later.",
                    headers={"Retry-After": str(window)}
                )

            return await func(*args, **kwargs)
        return wrapper
    return decorator

async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """Get current authenticated user from JWT token."""
    try:
        # Verify token
        payload = jwt_manager.verify_access_token(credentials.credentials)
        user_id = payload.get("sub")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload"
            )
        
        # Get user from database
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        
        # Check if user is active
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is deactivated"
            )
        
        # Check if account is locked
        if user.is_locked:
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account is temporarily locked"
            )
        
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )

async def get_current_verified_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current user and ensure email is verified."""
    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required"
        )
    return current_user

def require_roles(allowed_roles: List[str]):
    """Dependency to require specific roles."""
    def role_checker(current_user: User = Depends(get_current_verified_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions"
            )
        return current_user
    return role_checker

# Role-specific dependencies
async def get_admin_user(current_user: User = Depends(require_roles(["admin"]))) -> User:
    """Get current user and ensure admin role."""
    return current_user

async def get_user_or_admin(current_user: User = Depends(require_roles(["user", "admin"]))) -> User:
    """Get current user with user or admin role."""
    return current_user

class SecurityMiddleware:
    """Security middleware for logging and monitoring."""
    
    def __init__(self):
        self.failed_attempts = defaultdict(int)
        self.lockout_until = defaultdict(float)
    
    def check_ip_lockout(self, ip_address: str) -> bool:
        """Check if IP is locked out due to too many failed attempts."""
        if ip_address in self.lockout_until:
            if time.time() < self.lockout_until[ip_address]:
                return True
            else:
                # Lockout expired, reset
                del self.lockout_until[ip_address]
                self.failed_attempts[ip_address] = 0
        return False
    
    def record_failed_attempt(self, ip_address: str) -> None:
        """Record failed authentication attempt."""
        self.failed_attempts[ip_address] += 1
        
        # Lock IP after 10 failed attempts for 1 hour
        if self.failed_attempts[ip_address] >= 10:
            self.lockout_until[ip_address] = time.time() + 3600  # 1 hour
    
    def reset_failed_attempts(self, ip_address: str) -> None:
        """Reset failed attempts for successful login."""
        if ip_address in self.failed_attempts:
            del self.failed_attempts[ip_address]

security_middleware = SecurityMiddleware()

async def check_security_headers(request: Request):
    """Validate security headers and detect suspicious requests."""
    user_agent = request.headers.get("user-agent", "")
    
    # Block requests without user agent
    if not user_agent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User-Agent header required"
        )
    
    # Block known malicious user agents
    malicious_patterns = [
        "bot", "crawler", "spider", "scraper", "curl", "wget"
    ]
    if any(pattern in user_agent.lower() for pattern in malicious_patterns):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

def get_client_info(request: Request) -> dict:
    """Extract client information from request."""
    return {
        "ip_address": request.client.host,
        "user_agent": request.headers.get("user-agent", ""),
        "device_info": request.headers.get("x-device-info", ""),
        "forwarded_for": request.headers.get("x-forwarded-for", ""),
    }

# Optional user (for routes that work with or without authentication)
async def get_optional_user(
    request: Request,
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Get user if authenticated, None otherwise."""
    try:
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return None
        
        token = auth_header.replace("Bearer ", "")
        payload = jwt_manager.verify_access_token(token)
        user_id = payload.get("sub")
        
        if user_id:
            user = db.query(User).filter(
                User.id == user_id,
                User.is_active == True
            ).first()
            return user
    except:
        pass
    
    return None