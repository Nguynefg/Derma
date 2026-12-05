"""Google Identity Services: verify signed tokens, bind nonce, keep local sessions."""
import os
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import SECURE_COOKIE
from app.core.security import hash_password, rate_limit
from app.database.connection import get_db
from app.database.models import GoogleIdentity, User
from app.modules.auth.dependencies import start_session

router = APIRouter()
NONCE_COOKIE = 'derma_google_nonce'


def client_id():
    value = os.getenv('GOOGLE_CLIENT_ID', '').strip()
    return value if re.fullmatch(r'[\w.-]+\.apps\.googleusercontent\.com', value) else ''


@router.get('/api/v1/auth/providers')
def providers(response: Response):
    identity = client_id()
    if not identity:
        return {'google': None}
    nonce = secrets.token_urlsafe(32)
    response.set_cookie(NONCE_COOKIE, nonce, max_age=600, httponly=True,
                        secure=SECURE_COOKIE, samesite='strict', path='/api/v1/auth')
    return {'google': {'client_id': identity, 'nonce': nonce}}


class GoogleCredential(BaseModel):
    credential: str = Field(min_length=20, max_length=10000)


def google_transport():
    from google.auth.transport.requests import Request as GoogleRequest
    transport = GoogleRequest()
    return lambda *args, **kwargs: transport(*args, timeout=10, **kwargs)


def verified_identity(credential, audience):
    from google.auth.exceptions import GoogleAuthError, TransportError
    from google.oauth2.id_token import verify_oauth2_token
    try:
        return verify_oauth2_token(credential, google_transport(), audience=audience)
    except TransportError:
        raise
    except GoogleAuthError as error:
        raise ValueError('Invalid identity token') from error


@router.post('/api/v1/auth/google')
def google_login(body: GoogleCredential, request: Request, response: Response,
                 db: Session = Depends(get_db)):
    rate_limit(request, 'auth', 15)
    audience = client_id()
    if not audience:
        raise HTTPException(503, 'Đăng nhập Google chưa được cấu hình.')
    nonce = request.cookies.get(NONCE_COOKIE, '')
    if not nonce:
        raise HTTPException(403, 'Phiên đăng nhập Google đã hết hạn. Hãy mở lại cửa sổ đăng nhập.')
    try:
        claims = verified_identity(body.credential, audience)
    except ValueError:
        raise HTTPException(401, 'Không xác thực được tài khoản Google. Vui lòng thử lại.') from None
    except Exception:
        raise HTTPException(503, 'Chưa kết nối được dịch vụ đăng nhập. Vui lòng thử lại sau.') from None
    if not isinstance(claims.get('nonce'), str) or not secrets.compare_digest(claims['nonce'], nonce):
        raise HTTPException(403, 'Phiên đăng nhập không hợp lệ. Hãy mở lại cửa sổ đăng nhập.')
    subject = claims.get('sub', '')
    email = str(claims.get('email', '')).strip().lower()
    if (claims.get('email_verified') is not True or not isinstance(subject, str)
            or not subject or len(subject) > 255 or len(email) > 254
            or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)):
        raise HTTPException(401, 'Tài khoản Google chưa cung cấp email đã xác minh hợp lệ.')
    identity = db.get(GoogleIdentity, subject)
    if identity:
        user = db.get(User, identity.user_id)
        if not user:
            raise HTTPException(401, 'Tài khoản không còn khả dụng.')
    else:
        # Never join accounts based only on matching email; preserve local credentials/roles.
        if db.scalar(select(User.id).where(User.email == email)):
            raise HTTPException(409, 'Email này đã có tài khoản. Hãy đăng nhập bằng mật khẩu đã đăng ký.')
        user = User(email=email, name=str(claims.get('name') or 'Bạn đọc').strip()[:80] or 'Bạn đọc',
                    password_hash=hash_password(secrets.token_urlsafe(48)), role='user')
        db.add(user)
        try:
            db.flush()
            db.add(GoogleIdentity(subject=subject, user_id=user.id))
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, 'Tài khoản vừa được cập nhật. Vui lòng đăng nhập lại.') from None
    response.delete_cookie(NONCE_COOKIE, path='/api/v1/auth')
    return start_session(user, db, response, request)
