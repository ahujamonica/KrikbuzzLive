import logging
import os
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo import ASCENDING, DESCENDING, IndexModel
from starlette.middleware.cors import CORSMiddleware
from db import client, db
import admin
import auth
import ask
import chat
import llm
import matches
import predictions
from simulator import ensure_demo_match, simulator

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

INDEXES: dict[str, list[IndexModel]] = {
    "users": [
        IndexModel([("email", ASCENDING)], name="email_unique", unique=True),
        IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
    ],
    "balls": [
        IndexModel([("match_id", ASCENDING), ("seq", ASCENDING)], name="match_seq_unique", unique=True),
        IndexModel([("match_id", ASCENDING), ("game", ASCENDING), ("innings", ASCENDING), ("over", ASCENDING)], name="match_over"),
        IndexModel([("match_id", ASCENDING), ("commentary", ASCENDING)], name="match_commentary"),
    ],
    "predictions": [
        IndexModel([("match_id", ASCENDING), ("user_id", ASCENDING), ("game", ASCENDING), ("innings", ASCENDING),
                    ("over", ASCENDING)], name="one_per_user_over", unique=True),
        IndexModel([("match_id", ASCENDING), ("status", ASCENDING)], name="match_status"),
    ],
    "chat": [IndexModel([("match_id", ASCENDING), ("ts", DESCENDING)], name="match_ts")],
    "login_failures": [IndexModel([("expires_at", ASCENDING)], name="expires_ttl", expireAfterSeconds=0)],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)


app = FastAPI(title="Krikbuzz Live API")
api_router = APIRouter(prefix="/api")


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    # Never echo submitted values (e.g. passwords) back in 422 bodies.
    errors = [{k: v for k, v in e.items() if k not in ("input", "ctx", "url")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@api_router.get("/health")
async def health():
    return {"status": "ok"}


api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(matches.router)
api_router.include_router(predictions.router)
api_router.include_router(chat.router)
api_router.include_router(ask.router)
app.include_router(api_router)
app.add_api_websocket_route("/ws", matches.ws_endpoint)
app.add_api_websocket_route("/api/ws", matches.ws_endpoint)  # same hub, reachable via the /api ingress rule

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ["CORS_ORIGINS"].split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await ensure_indexes()  # unique email index must exist before seeding / signups
    await auth.seed_admin()
    logger.info("Admin seeded: %s", os.environ["ADMIN_EMAIL"])
    await ensure_demo_match()
    simulator.start()


@app.on_event("shutdown")
async def shutdown():
    await simulator.stop()
    await llm.aclose()
    client.close()
