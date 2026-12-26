from datetime import datetime, timezone
from typing import Annotated, Any, Literal, Optional
from bson import ObjectId
from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, field_validator

PyObjectId = Annotated[str, BeforeValidator(lambda v: str(v) if isinstance(v, ObjectId) else v)]
Role = Literal["fan", "admin"]


class BaseDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: Optional[PyObjectId] = Field(default=None, alias="_id")

    @classmethod
    def from_mongo(cls, doc: dict[str, Any]):
        return cls.model_validate(doc)

    def to_mongo(self) -> dict[str, Any]:
        data = self.model_dump(by_alias=True, exclude_none=True)
        data.pop("_id", None)
        return data


class UserDoc(BaseDocument):
    email: str
    name: str
    role: Role = "fan"
    password_hash: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: Role
    created_at: str

    @classmethod
    def from_doc(cls, u: UserDoc) -> "UserOut":
        return cls(id=u.id, email=u.email, name=u.name, role=u.role, created_at=u.created_at)


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    name: str = Field(min_length=1, max_length=60)

    @field_validator("password")
    @classmethod
    def bcrypt_limit(cls, v: str) -> str:
        if len(v.encode()) > 72:
            raise ValueError("password must be at most 72 bytes")
        return v

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be blank")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class AuthOut(BaseModel):
    token: str
    user: UserOut


class TeamOut(BaseModel):
    code: str
    name: str


class MatchDoc(BaseDocument):
    title: str
    format: str
    overs: int
    paused: bool = False
    teams: list[TeamOut]
    created_at: str


class SimulateIn(BaseModel):
    action: Literal["ball", "pause", "resume"] = "ball"
