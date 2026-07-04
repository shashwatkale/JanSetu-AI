from fastapi import APIRouter, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from typing import List
import logging
from datetime import datetime, timedelta

from database import get_db
from auth_models import User, EmailVerificationToken, PasswordResetToken, AuditLog
from auth_schemas import (
    UserRegistration, UserLogin, GoogleLogin, UserResponse, Token,
    RefreshTokenRequest, ForgotPassword, ResetPassword, ChangePassword,
    UserProfile, Message, AdminUserCreate, AdminUserUpdate, UsersList,
    AuditLogsList, EmailVerification
)
from auth_utils import (
    get_password_hash, verify_password, create_access_token, create_refresh_token,
    jwt_manager, SecurityManager, password_manager
)
from oauth_service import oauth_service
from auth_middleware import (
    get_current_user, get_current_verified_user, get_admin_user,
    rate_limit, get_client_info, security_middleware
)
from email_service import send_verification_email, send_password_reset_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=Message)
@rate_limit(limit=5, window=300)  # 5 attempts per 5 minutes
async def register(
    request: Request,
    user_data: UserRegistration,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Register a new user."""
    client_info = get_client_info(request)
    security_mgr = SecurityManager(db)
    
    # Check if email already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        # Log attempt for security monitoring
        security_mgr.log_security_event(
            user_id=None,
            action="register_attempt_existing_email",
            success=False,
            details={"email": user_data.email},
            ip_address=client_info["ip_address"],
            user_agent=client_info["user_agent"]
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Check phone number if provided
    if user_data.phone_number:
        existing_phone = db.query(User).filter(User.phone_number == user_data.phone_number).first()
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number already registered"
            )
    
    # Create new user
    user = User(
        email=user_data.email,
        password_hash=get_password_hash(user_data.password),
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        phone_number=user_data.phone_number,
        country=user_data.country,
        state=user_data.state,
        city=user_data.city,
        gender=user_data.gender,
        role="user"  # Always set to user, never from frontend
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Generate email verification token
    verification_token = password_manager.generate_token()
    token_record = EmailVerificationToken(
        user_id=user.id,
        token=verification_token,
        expires_at=datetime.utcnow() + timedelta(hours=24)
    )
    db.add(token_record)
    db.commit()
    
    # Send verification email
    background_tasks.add_task(
        send_verification_email,
        user.email,
        user.first_name,
        verification_token
    )
    
    # Log successful registration
    security_mgr.log_security_event(
        user_id=str(user.id),
        action="user_registered",
        success=True,
        ip_address=client_info["ip_address"],
        user_agent=client_info["user_agent"]
    )
    
    return Message(message="Registration successful. Please check your email for verification.")

@router.post("/login", response_model=Token)
@rate_limit(limit=10, window=300)  # 10 attempts per 5 minutes
async def login(
    request: Request,
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    """Authenticate user and return JWT tokens."""
    client_info = get_client_info(request)
    security_mgr = SecurityManager(db)
    
    # Check IP lockout
    if security_middleware.check_ip_lockout(client_info["ip_address"]):
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="IP address temporarily locked due to too many failed attempts"
        )
    
    # Find user
    user = db.query(User).filter(User.email == credentials.email).first()
    if not user:
        security_middleware.record_failed_attempt(client_info["ip_address"])
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Check account status
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is deactivated"
        )
    
    if security_mgr.is_account_locked(user):
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account is temporarily locked due to too many failed login attempts"
        )
    
    # Verify password
    if not user.password_hash or not verify_password(credentials.password, user.password_hash):
        security_mgr.handle_failed_login(user, client_info["ip_address"])
        security_middleware.record_failed_attempt(client_info["ip_address"])
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Successful login
    security_mgr.handle_successful_login(user, client_info["ip_address"])
    security_middleware.reset_failed_attempts(client_info["ip_address"])
    
    # Create tokens
    access_token = create_access_token(user)
    refresh_token = create_refresh_token(
        str(user.id), db,
        device_info=client_info["device_info"],
        ip_address=client_info["ip_address"]
    )
    
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=900  # 15 minutes
    )

@router.post("/google", response_model=Token)
@rate_limit(limit=10, window=300)
async def google_login(
    request: Request,
    google_data: GoogleLogin,
    db: Session = Depends(get_db)
):
    """Authenticate with Google OAuth."""
    client_info = get_client_info(request)
    security_mgr = SecurityManager(db)
    
    try:
        # Verify Google token
        google_info = await oauth_service.google.verify_token(google_data.token)
        
        # Find or create user
        user = oauth_service.google.find_or_create_user(google_info, db)
        
        # Check account status
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is deactivated"
            )
        
        # Update last login
        user.last_login = datetime.utcnow()
        db.commit()
        
        # Log successful OAuth login
        security_mgr.log_security_event(
            user_id=str(user.id),
            action="oauth_login_google",
            success=True,
            ip_address=client_info["ip_address"],
            user_agent=client_info["user_agent"]
        )
        
        # Create tokens
        access_token = create_access_token(user)
        refresh_token = create_refresh_token(
            str(user.id), db,
            device_info=client_info["device_info"],
            ip_address=client_info["ip_address"]
        )
        
        return Token(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=900
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Google OAuth error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Google authentication failed"
        )

@router.post("/refresh", response_model=Token)
async def refresh_token(
    request: Request,
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """Refresh access token using refresh token."""
    client_info = get_client_info(request)
    
    # Verify refresh token
    db_token = jwt_manager.verify_refresh_token(token_data.refresh_token, db)
    if not db_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    # Get user
    user = db.query(User).filter(User.id == db_token.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
    
    # Revoke old refresh token (token rotation)
    jwt_manager.revoke_refresh_token(token_data.refresh_token, db)
    
    # Create new tokens
    access_token = create_access_token(user)
    new_refresh_token = create_refresh_token(
        str(user.id), db,
        device_info=client_info["device_info"],
        ip_address=client_info["ip_address"]
    )
    
    return Token(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=900
    )

@router.post("/logout", response_model=Message)
async def logout(
    token_data: RefreshTokenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout user by revoking refresh token."""
    jwt_manager.revoke_refresh_token(token_data.refresh_token, db)
    
    # Log logout
    security_mgr = SecurityManager(db)
    security_mgr.log_security_event(
        user_id=str(current_user.id),
        action="logout",
        success=True
    )
    
    return Message(message="Logged out successfully")

@router.post("/logout-all", response_model=Message)
async def logout_all(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logout from all devices by revoking all refresh tokens."""
    count = jwt_manager.revoke_all_tokens(str(current_user.id), db)
    
    # Log logout all
    security_mgr = SecurityManager(db)
    security_mgr.log_security_event(
        user_id=str(current_user.id),
        action="logout_all_devices",
        success=True,
        details={"revoked_tokens": count}
    )
    
    return Message(message=f"Logged out from {count} devices")

@router.post("/forgot-password", response_model=Message)
@rate_limit(limit=3, window=300)  # 3 attempts per 5 minutes
async def forgot_password(
    request: Request,
    data: ForgotPassword,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Send password reset email."""
    client_info = get_client_info(request)
    
    user = db.query(User).filter(User.email == data.email).first()
    
    if user and user.is_active:
        # Generate reset token
        reset_token = password_manager.generate_token()
        token_record = PasswordResetToken(
            user_id=user.id,
            token=reset_token,
            expires_at=datetime.utcnow() + timedelta(hours=1)  # 1 hour expiry
        )
        db.add(token_record)
        db.commit()
        
        # Send reset email
        background_tasks.add_task(
            send_password_reset_email,
            user.email,
            user.first_name,
            reset_token
        )
        
        # Log password reset request
        security_mgr = SecurityManager(db)
        security_mgr.log_security_event(
            user_id=str(user.id),
            action="password_reset_requested",
            success=True,
            ip_address=client_info["ip_address"]
        )
    
    # Always return success message for security
    return Message(message="If the email exists, a password reset link has been sent.")

@router.post("/reset-password", response_model=Message)
async def reset_password(
    request: Request,
    data: ResetPassword,
    db: Session = Depends(get_db)
):
    """Reset password using reset token."""
    client_info = get_client_info(request)
    
    # Find and validate token
    token_record = db.query(PasswordResetToken).filter(
        PasswordResetToken.token == data.token,
        PasswordResetToken.used == False
    ).first()
    
    if not token_record or not token_record.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    # Get user
    user = db.query(User).filter(User.id == token_record.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update password
    user.password_hash = get_password_hash(data.new_password)
    user.failed_login_attempts = 0  # Reset failed attempts
    user.account_locked_until = None  # Unlock account
    
    # Mark token as used
    token_record.used = True
    
    db.commit()
    
    # Revoke all refresh tokens (logout from all devices)
    jwt_manager.revoke_all_tokens(str(user.id), db)
    
    # Log password reset
    security_mgr = SecurityManager(db)
    security_mgr.log_security_event(
        user_id=str(user.id),
        action="password_reset_completed",
        success=True,
        ip_address=client_info["ip_address"]
    )
    
    return Message(message="Password reset successful. Please login with your new password.")

@router.post("/verify-email", response_model=Message)
async def verify_email(
    request: Request,
    data: EmailVerification,
    db: Session = Depends(get_db)
):
    """Verify user email using verification token."""
    client_info = get_client_info(request)
    
    # Find and validate token
    token_record = db.query(EmailVerificationToken).filter(
        EmailVerificationToken.token == data.token,
        EmailVerificationToken.used == False
    ).first()
    
    if not token_record or not token_record.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token"
        )
    
    # Get and verify user
    user = db.query(User).filter(User.id == token_record.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Verify email
    user.is_verified = True
    token_record.used = True
    
    db.commit()
    
    # Log email verification
    security_mgr = SecurityManager(db)
    security_mgr.log_security_event(
        user_id=str(user.id),
        action="email_verified",
        success=True,
        ip_address=client_info["ip_address"]
    )
    
    return Message(message="Email verified successfully")

# User profile endpoints
@router.get("/profile", response_model=UserResponse)
async def get_profile(current_user: User = Depends(get_current_user)):
    """Get user profile."""
    return current_user

@router.put("/profile", response_model=UserResponse)
async def update_profile(
    profile_data: UserProfile,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """Update user profile."""
    # Update user fields
    for field, value in profile_data.dict(exclude_unset=True).items():
        if hasattr(current_user, field):
            setattr(current_user, field, value)
    
    db.commit()
    db.refresh(current_user)
    
    return current_user

@router.put("/change-password", response_model=Message)
async def change_password(
    password_data: ChangePassword,
    current_user: User = Depends(get_current_verified_user),
    db: Session = Depends(get_db)
):
    """Change user password."""
    # Verify current password
    if not current_user.password_hash or not verify_password(password_data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    
    # Update password
    current_user.password_hash = get_password_hash(password_data.new_password)
    db.commit()
    
    # Revoke all refresh tokens except current session
    jwt_manager.revoke_all_tokens(str(current_user.id), db)
    
    # Log password change
    security_mgr = SecurityManager(db)
    security_mgr.log_security_event(
        user_id=str(current_user.id),
        action="password_changed",
        success=True
    )
    
    return Message(message="Password changed successfully. Please login again.")

# Admin endpoints
admin_router = APIRouter(prefix="/admin", tags=["Admin"])

@admin_router.get("/users", response_model=UsersList)
async def get_users(
    page: int = 1,
    per_page: int = 50,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Get all users (admin only)."""
    offset = (page - 1) * per_page
    
    users = db.query(User).offset(offset).limit(per_page).all()
    total = db.query(User).count()
    
    return UsersList(
        users=users,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=(total + per_page - 1) // per_page
    )

@admin_router.post("/users", response_model=UserResponse)
async def create_user(
    user_data: AdminUserCreate,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """Create user (admin only)."""
    # Check if email exists
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists"
        )
    
    # Create user
    user = User(
        **user_data.dict(exclude={"password"}),
        password_hash=get_password_hash(user_data.password) if user_data.password else None
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user

# Include admin router
router.include_router(admin_router)