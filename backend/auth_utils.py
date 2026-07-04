import os
import jwt
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt as jose_jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from auth_models import User, RefreshToken, AuditLog

# Password hashing
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# JWT Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 7

class JWTManager:
    def __init__(self):
        self.secret_key = SECRET_KEY
        self.algorithm = ALGORITHM
        self.access_token_expire = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        self.refresh_token_expire = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    
    def create_access_token(self, data: Dict[str, Any]) -> str:
        """Create JWT access token with short expiration."""
        to_encode = data.copy()
        expire = datetime.utcnow() + self.access_token_expire
        to_encode.update({
            "exp": expire,
            "type": "access",
            "iat": datetime.utcnow()
        })
        return jose_jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(self, user_id: str, db: Session, 
                           device_info: Optional[str] = None, 
                           ip_address: Optional[str] = None) -> str:
        """Create refresh token and store in database."""
        # Generate random token
        token = secrets.token_urlsafe(64)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        # Store in database
        db_token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=datetime.utcnow() + self.refresh_token_expire,
            device_info=device_info,
            ip_address=ip_address
        )
        db.add(db_token)
        db.commit()
        
        return token
    
    def verify_access_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode access token."""
        try:
            payload = jose_jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            if payload.get("type") != "access":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token type"
                )
            return payload
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid access token"
            )
    
    def verify_refresh_token(self, token: str, db: Session) -> Optional[RefreshToken]:
        """Verify refresh token against database."""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        db_token = db.query(RefreshToken).filter(
            RefreshToken.token_hash == token_hash,
            RefreshToken.is_revoked == False
        ).first()
        
        if not db_token or not db_token.is_valid:
            return None
        
        return db_token
    
    def revoke_refresh_token(self, token: str, db: Session) -> bool:
        """Revoke a refresh token."""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        db_token = db.query(RefreshToken).filter(
            RefreshToken.token_hash == token_hash
        ).first()
        
        if db_token:
            db_token.is_revoked = True
            db.commit()
            return True
        return False
    
    def revoke_all_tokens(self, user_id: str, db: Session) -> int:
        """Revoke all refresh tokens for a user (logout from all devices)."""
        count = db.query(RefreshToken).filter(
            RefreshToken.user_id == user_id,
            RefreshToken.is_revoked == False
        ).update({RefreshToken.is_revoked: True})
        db.commit()
        return count
    
    def cleanup_expired_tokens(self, db: Session) -> int:
        """Clean up expired refresh tokens."""
        count = db.query(RefreshToken).filter(
            RefreshToken.expires_at < datetime.utcnow()
        ).delete()
        db.commit()
        return count

class PasswordManager:
    @staticmethod
    def hash_password(password: str) -> str:
        """Hash password using bcrypt."""
        return pwd_context.hash(password)
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify password against hash."""
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def generate_token() -> str:
        """Generate secure random token."""
        return secrets.token_urlsafe(32)

class SecurityManager:
    def __init__(self, db: Session):
        self.db = db
    
    def log_security_event(self, user_id: Optional[str], action: str, 
                          success: bool = True, details: Optional[Dict] = None,
                          ip_address: Optional[str] = None,
                          user_agent: Optional[str] = None) -> None:
        """Log security-related events."""
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            success=success,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent
        )
        self.db.add(audit_log)
        self.db.commit()
    
    def handle_failed_login(self, user: User, ip_address: Optional[str] = None) -> None:
        """Handle failed login attempt."""
        user.failed_login_attempts += 1
        
        # Lock account after 5 failed attempts for 30 minutes
        if user.failed_login_attempts >= 5:
            user.account_locked_until = datetime.utcnow() + timedelta(minutes=30)
        
        self.db.commit()
        
        # Log the failed attempt
        self.log_security_event(
            user_id=str(user.id),
            action="login_failed",
            success=False,
            details={"attempts": user.failed_login_attempts},
            ip_address=ip_address
        )
    
    def handle_successful_login(self, user: User, ip_address: Optional[str] = None) -> None:
        """Handle successful login."""
        user.failed_login_attempts = 0
        user.account_locked_until = None
        user.last_login = datetime.utcnow()
        self.db.commit()
        
        # Log successful login
        self.log_security_event(
            user_id=str(user.id),
            action="login_success",
            success=True,
            ip_address=ip_address
        )
    
    def is_account_locked(self, user: User) -> bool:
        """Check if account is locked."""
        return user.is_locked

# Global instances
jwt_manager = JWTManager()
password_manager = PasswordManager()

# Utility functions
def get_password_hash(password: str) -> str:
    return password_manager.hash_password(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_manager.verify_password(plain_password, hashed_password)

def create_access_token(user: User) -> str:
    return jwt_manager.create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_verified": user.is_verified
    })

def create_refresh_token(user_id: str, db: Session, device_info: str = None, ip_address: str = None) -> str:
    return jwt_manager.create_refresh_token(user_id, db, device_info, ip_address)