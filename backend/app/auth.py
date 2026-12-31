import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import ADMIN_TOKEN

_bearer = HTTPBearer(auto_error=False, description="Token administrativo (ADMIN_TOKEN)")


def require_admin(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    token = credentials.credentials if credentials else ""
    # Comparação em tempo constante: a demora da resposta não revela o token aos poucos.
    if not secrets.compare_digest(token.encode(), ADMIN_TOKEN.encode()):
        raise HTTPException(
            status_code=401,
            detail="Credencial administrativa ausente ou invalida",
            headers={"WWW-Authenticate": "Bearer"},
        )
