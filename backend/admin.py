from fastapi import APIRouter, Depends
import llm
from auth import require_admin
from db import db
from models import UserDoc, UserOut

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/users")
async def list_users():
    docs = await db.users.find({}).sort("created_at", -1).to_list(200)
    return {"users": [UserOut.from_doc(UserDoc.from_mongo(d)) for d in docs]}


@router.get("/llm-usage")
async def llm_usage():
    return await llm.usage()
