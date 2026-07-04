import os
import httpx
from typing import Optional, Dict, Any
from google.auth.transport import requests
from google.oauth2 import id_token
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from auth_models import User
from auth_utils import get_password_hash
import logging

logger = logging.getLogger(__name__)

class GoogleOAuth:
    def __init__(self):
        self.client_id = os.getenv("GOOGLE_CLIENT_ID")
        self.client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
        
        if not self.client_id:
            logger.warning("GOOGLE_CLIENT_ID not set in environment variables")
    
    async def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify Google ID token and return user info."""
        if not self.client_id:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Google login is not configured on this server"
            )

        try:
            # Verify the token with Google
            id_info = id_token.verify_oauth2_token(
                token, 
                requests.Request(), 
                self.client_id
            )
            
            # Verify the issuer
            if id_info['iss'] not in ['accounts.google.com', 'https://accounts.google.com']:
                raise ValueError('Wrong issuer.')
            
            return {
                'google_id': id_info['sub'],
                'email': id_info.get('email'),
                'email_verified': id_info.get('email_verified', False),
                'first_name': id_info.get('given_name', ''),
                'last_name': id_info.get('family_name', ''),
                'profile_picture': id_info.get('picture'),
                'locale': id_info.get('locale')
            }
            
        except ValueError as e:
            logger.error(f"Google token verification failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Google token"
            )
        except Exception as e:
            logger.error(f"Google OAuth error: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Google authentication failed"
            )
    
    def find_or_create_user(self, google_info: Dict[str, Any], db: Session) -> User:
        """Find existing user or create new one from Google info."""
        google_id = google_info['google_id']
        email = google_info['email']
        
        if not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email not provided by Google"
            )
        
        # First, try to find user by Google ID
        user = db.query(User).filter(User.google_id == google_id).first()
        if user:
            # Update user info from Google
            self._update_user_from_google(user, google_info, db)
            return user
        
        # Try to find user by email
        user = db.query(User).filter(User.email == email).first()
        if user:
            # Link existing account with Google
            user.google_id = google_id
            if not user.is_verified and google_info.get('email_verified'):
                user.is_verified = True
            if google_info.get('profile_picture') and not user.profile_picture:
                user.profile_picture = google_info['profile_picture']
            db.commit()
            return user
        
        # Create new user
        user = User(
            email=email,
            google_id=google_id,
            first_name=google_info.get('first_name', 'User'),
            last_name=google_info.get('last_name', ''),
            profile_picture=google_info.get('profile_picture'),
            is_verified=google_info.get('email_verified', False),
            role='user'
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        return user
    
    def _update_user_from_google(self, user: User, google_info: Dict[str, Any], db: Session) -> None:
        """Update existing user with fresh Google info."""
        updated = False
        
        # Update profile picture if not set
        if google_info.get('profile_picture') and not user.profile_picture:
            user.profile_picture = google_info['profile_picture']
            updated = True
        
        # Verify email if Google says it's verified
        if google_info.get('email_verified') and not user.is_verified:
            user.is_verified = True
            updated = True
        
        # Update names if they're empty
        if google_info.get('first_name') and not user.first_name.strip():
            user.first_name = google_info['first_name']
            updated = True
        
        if google_info.get('last_name') and not user.last_name.strip():
            user.last_name = google_info['last_name']
            updated = True
        
        if updated:
            db.commit()

class FacebookOAuth:
    """Facebook OAuth implementation (future enhancement)."""
    def __init__(self):
        self.app_id = os.getenv("FACEBOOK_APP_ID")
        self.app_secret = os.getenv("FACEBOOK_APP_SECRET")
    
    async def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify Facebook access token."""
        # Implementation for Facebook OAuth
        pass

class TwitterOAuth:
    """Twitter OAuth implementation (future enhancement)."""
    def __init__(self):
        self.client_id = os.getenv("TWITTER_CLIENT_ID")
        self.client_secret = os.getenv("TWITTER_CLIENT_SECRET")
    
    async def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify Twitter OAuth token."""
        # Implementation for Twitter OAuth
        pass

# OAuth service factory
class OAuthService:
    def __init__(self):
        self.google = GoogleOAuth()
        self.facebook = FacebookOAuth()  # Future enhancement
        self.twitter = TwitterOAuth()    # Future enhancement
    
    def get_provider(self, provider: str):
        """Get OAuth provider instance."""
        providers = {
            'google': self.google,
            'facebook': self.facebook,
            'twitter': self.twitter
        }
        
        if provider not in providers:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported OAuth provider: {provider}"
            )
        
        return providers[provider]

# Global OAuth service instance
oauth_service = OAuthService()