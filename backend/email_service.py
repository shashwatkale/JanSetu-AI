import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
import logging

logger = logging.getLogger(__name__)

class EmailService:
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME")
        self.smtp_password = os.getenv("SMTP_PASSWORD")
        self.from_email = os.getenv("FROM_EMAIL", self.smtp_username)
        self.from_name = os.getenv("FROM_NAME", "JanSetu AI")
        self.frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
    
    def send_email(self, to_email: str, subject: str, html_body: str, text_body: Optional[str] = None) -> bool:
        """Send email using SMTP."""
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{self.from_name} <{self.from_email}>"
            msg["To"] = to_email
            
            # Add text version if provided
            if text_body:
                text_part = MIMEText(text_body, "plain")
                msg.attach(text_part)
            
            # Add HTML version
            html_part = MIMEText(html_body, "html")
            msg.attach(html_part)
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}")
            return False

    def get_verification_email_template(self, first_name: str, verification_token: str) -> tuple:
        """Get email verification template."""
        verification_url = f"{self.frontend_url}/verify-email?token={verification_token}"
        
        subject = "Verify Your JanSetu AI Account"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Email Verification</title>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .header {{
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 20px;
                    text-align: center;
                    border-radius: 10px 10px 0 0;
                }}
                .content {{
                    background: #f8f9fa;
                    padding: 30px;
                    border-radius: 0 0 10px 10px;
                }}
                .button {{
                    display: inline-block;
                    padding: 12px 30px;
                    background: #007bff;
                    color: white;
                    text-decoration: none;
                    border-radius: 5px;
                    margin: 20px 0;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    color: #666;
                    font-size: 12px;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Welcome to JanSetu AI!</h1>
            </div>
            <div class="content">
                <h2>Hello {first_name},</h2>
                <p>Thank you for registering with JanSetu AI, your civic complaint platform powered by AI.</p>
                <p>To complete your registration and start submitting civic complaints, please verify your email address by clicking the button below:</p>
                <p style="text-align: center;">
                    <a href="{verification_url}" class="button">Verify Email Address</a>
                </p>
                <p>If the button doesn't work, you can copy and paste this link into your browser:</p>
                <p><a href="{verification_url}">{verification_url}</a></p>
                <p><strong>This verification link will expire in 24 hours.</strong></p>
                <p>If you didn't create this account, please ignore this email.</p>
                <p>Best regards,<br>The JanSetu AI Team</p>
            </div>
            <div class="footer">
                <p>© 2024 JanSetu AI. All rights reserved.</p>
                <p>This is an automated message, please do not reply to this email.</p>
            </div>
        </body>
        </html>
        """
        
        text_body = f"""
        Welcome to JanSetu AI!
        
        Hello {first_name},
        
        Thank you for registering with JanSetu AI, your civic complaint platform powered by AI.
        
        To complete your registration, please verify your email address by visiting:
        {verification_url}
        
        This verification link will expire in 24 hours.
        
        If you didn't create this account, please ignore this email.
        
        Best regards,
        The JanSetu AI Team
        """
        
        return subject, html_body, text_body

    def get_password_reset_template(self, first_name: str, reset_token: str) -> tuple:
        """Get password reset email template."""
        reset_url = f"{self.frontend_url}/reset-password?token={reset_token}"
        
        subject = "Reset Your JanSetu AI Password"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Password Reset</title>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .header {{
                    background: linear-gradient(135deg, #ff6b6b 0%, #ee5a24 100%);
                    color: white;
                    padding: 20px;
                    text-align: center;
                    border-radius: 10px 10px 0 0;
                }}
                .content {{
                    background: #f8f9fa;
                    padding: 30px;
                    border-radius: 0 0 10px 10px;
                }}
                .button {{
                    display: inline-block;
                    padding: 12px 30px;
                    background: #dc3545;
                    color: white;
                    text-decoration: none;
                    border-radius: 5px;
                    margin: 20px 0;
                }}
                .warning {{
                    background: #fff3cd;
                    border: 1px solid #ffeaa7;
                    padding: 15px;
                    border-radius: 5px;
                    margin: 20px 0;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    color: #666;
                    font-size: 12px;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Password Reset Request</h1>
            </div>
            <div class="content">
                <h2>Hello {first_name},</h2>
                <p>We received a request to reset your password for your JanSetu AI account.</p>
                <p>To reset your password, click the button below:</p>
                <p style="text-align: center;">
                    <a href="{reset_url}" class="button">Reset Password</a>
                </p>
                <p>If the button doesn't work, you can copy and paste this link into your browser:</p>
                <p><a href="{reset_url}">{reset_url}</a></p>
                <div class="warning">
                    <strong>Security Notice:</strong>
                    <ul>
                        <li>This password reset link will expire in 1 hour</li>
                        <li>If you didn't request this reset, please ignore this email</li>
                        <li>Your password will not be changed unless you click the link above</li>
                    </ul>
                </div>
                <p>If you continue to have problems, please contact our support team.</p>
                <p>Best regards,<br>The JanSetu AI Team</p>
            </div>
            <div class="footer">
                <p>© 2024 JanSetu AI. All rights reserved.</p>
                <p>This is an automated message, please do not reply to this email.</p>
            </div>
        </body>
        </html>
        """
        
        text_body = f"""
        Password Reset Request - JanSetu AI
        
        Hello {first_name},
        
        We received a request to reset your password for your JanSetu AI account.
        
        To reset your password, visit:
        {reset_url}
        
        Security Notice:
        - This password reset link will expire in 1 hour
        - If you didn't request this reset, please ignore this email
        - Your password will not be changed unless you click the link above
        
        If you continue to have problems, please contact our support team.
        
        Best regards,
        The JanSetu AI Team
        """
        
        return subject, html_body, text_body

    def get_welcome_email_template(self, first_name: str) -> tuple:
        """Get welcome email template for verified users."""
        subject = "Welcome to JanSetu AI - Let's Make Our Cities Better!"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Welcome to JanSetu AI</title>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .header {{
                    background: linear-gradient(135deg, #00b894 0%, #00cec9 100%);
                    color: white;
                    padding: 20px;
                    text-align: center;
                    border-radius: 10px 10px 0 0;
                }}
                .content {{
                    background: #f8f9fa;
                    padding: 30px;
                    border-radius: 0 0 10px 10px;
                }}
                .feature {{
                    background: white;
                    padding: 15px;
                    margin: 15px 0;
                    border-left: 4px solid #00b894;
                    border-radius: 5px;
                }}
                .button {{
                    display: inline-block;
                    padding: 12px 30px;
                    background: #00b894;
                    color: white;
                    text-decoration: none;
                    border-radius: 5px;
                    margin: 20px 0;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    color: #666;
                    font-size: 12px;
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>🎉 Welcome to JanSetu AI!</h1>
                <p>Your civic participation just got smarter</p>
            </div>
            <div class="content">
                <h2>Hello {first_name},</h2>
                <p>Congratulations! Your email has been verified and your JanSetu AI account is now active.</p>
                
                <h3>What can you do with JanSetu AI?</h3>
                
                <div class="feature">
                    <h4>📱 Smart Complaint Submission</h4>
                    <p>Upload photos of civic issues and let our AI automatically categorize and route them to the right authorities.</p>
                </div>
                
                <div class="feature">
                    <h4>🤖 AI-Powered Analysis</h4>
                    <p>Our advanced AI analyzes your images and generates detailed complaint descriptions automatically.</p>
                </div>
                
                <div class="feature">
                    <h4>📊 Track Progress</h4>
                    <p>Monitor the status of your complaints and see real-time updates from municipal authorities.</p>
                </div>
                
                <div class="feature">
                    <h4>🚀 Quick Resolution</h4>
                    <p>Smart routing ensures your complaints reach the right department for faster resolution.</p>
                </div>
                
                <p style="text-align: center;">
                    <a href="{self.frontend_url}/dashboard" class="button">Start Submitting Complaints</a>
                </p>
                
                <p>Ready to make your city better? Start by submitting your first civic complaint!</p>
                
                <p>If you have any questions, feel free to reach out to our support team.</p>
                
                <p>Best regards,<br>The JanSetu AI Team</p>
            </div>
            <div class="footer">
                <p>© 2024 JanSetu AI. Making cities better through technology.</p>
            </div>
        </body>
        </html>
        """
        
        text_body = f"""
        Welcome to JanSetu AI!
        
        Hello {first_name},
        
        Congratulations! Your email has been verified and your JanSetu AI account is now active.
        
        What can you do with JanSetu AI?
        
        📱 Smart Complaint Submission
        Upload photos of civic issues and let our AI automatically categorize and route them.
        
        🤖 AI-Powered Analysis
        Our advanced AI analyzes your images and generates detailed complaint descriptions.
        
        📊 Track Progress
        Monitor the status of your complaints and see real-time updates.
        
        🚀 Quick Resolution
        Smart routing ensures your complaints reach the right department faster.
        
        Start submitting complaints at: {self.frontend_url}/dashboard
        
        Best regards,
        The JanSetu AI Team
        """
        
        return subject, html_body, text_body

# Global email service instance
email_service = EmailService()

# Convenience functions
async def send_verification_email(email: str, first_name: str, token: str) -> bool:
    """Send email verification email."""
    subject, html_body, text_body = email_service.get_verification_email_template(first_name, token)
    return email_service.send_email(email, subject, html_body, text_body)

async def send_password_reset_email(email: str, first_name: str, token: str) -> bool:
    """Send password reset email."""
    subject, html_body, text_body = email_service.get_password_reset_template(first_name, token)
    return email_service.send_email(email, subject, html_body, text_body)

async def send_welcome_email(email: str, first_name: str) -> bool:
    """Send welcome email after verification."""
    subject, html_body, text_body = email_service.get_welcome_email_template(first_name)
    return email_service.send_email(email, subject, html_body, text_body)