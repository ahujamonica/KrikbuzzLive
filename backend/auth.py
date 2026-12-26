import os
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import DuplicateKeyError
from db import db
from models import AuthOut, LoginIn, SignupIn, UserDoc, UserOut

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_EXPIRE_DAYS = int(os.environ["JWT_EXPIRE_DAYS"])
JWT_ALG = "HS256"

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user: UserDoc) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": user.id, "role": user.role, "iat": now, "exp": now + timedelta(days=JWT_EXPIRE_DAYS)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


async def user_from_token(token: str) -> UserDoc:
    """Shared by HTTP deps and (later) the /ws handshake."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        oid = ObjectId(payload["sub"])
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    doc = await db.users.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User no longer exists")
    return UserDoc.from_mongo(doc)


async def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> UserDoc:
    if not creds or creds.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token", headers={"WWW-Authenticate": "Bearer"})
    return await user_from_token(creds.credentials)


def require_role(*roles: str):
    async def dep(user: UserDoc = Depends(get_current_user)) -> UserDoc:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient role")
        return user
    return dep


require_admin = require_role("admin")


def auth_response(user: UserDoc) -> AuthOut:
    return AuthOut(token=create_token(user), user=UserOut.from_doc(user))


@router.post("/signup", response_model=AuthOut, status_code=201)
async def signup(body: SignupIn):
    user = UserDoc(email=body.email.lower(), name=body.name, role="fan", password_hash=hash_password(body.password))
    try:
        res = await db.users.insert_one(user.to_mongo())
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user.id = str(res.inserted_id)
    return auth_response(user)


@router.post("/login", response_model=AuthOut)
async def login(body: LoginIn):
    doc = await db.users.find_one({"email": body.email.lower()})
    if not doc or not verify_password(body.password, doc["password_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return auth_response(UserDoc.from_mongo(doc))


@router.get("/me", response_model=UserOut)
async def me(user: UserDoc = Depends(get_current_user)):
    return UserOut.from_doc(user)


async def seed_admin() -> None:
    email = os.environ["ADMIN_EMAIL"].lower()
    password = os.environ["ADMIN_PASSWORD"]
    existing = await db.users.find_one({"email": email})
    if not existing:
        admin = UserDoc(email=email, name=os.environ["ADMIN_NAME"], role="admin", password_hash=hash_password(password))
        await db.users.insert_one(admin.to_mongo())
        return
    update = {"role": "admin"}
    if not verify_password(password, existing["password_hash"]):
        update["password_hash"] = hash_password(password)
    await db.users.update_one({"_id": existing["_id"]}, {"$set": update})
