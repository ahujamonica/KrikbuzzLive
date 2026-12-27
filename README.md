# 🏏 Krikbuzz Live

A real-time cricket match centre with a simulated T20 match, live scores, predictions, fan chat and AI features.

**Live app:** https://krikbuzz.ahujamonica9321.workers.dev

## Tested: realtime

| 50 WebSocket clients on the live `/ws` | Result |
|---|---|
| Connected | 50/50 |
| Missed balls | 0 |
| Widest gap between clients | 0.10 s |

The gap measures the spread between clients, not server-to-phone delay.

## Features

- **Live match:** score, wickets, legal overs, run rate and ball-by-ball feed
- **Reconnect replay:** missed balls arrive in order (try **Test reconnect**)
- **Predictions:** next-over runs, 10 points exact, 3 adjacent, with a leaderboard
- **Fan chat:** rate limited to 5 messages per 10 seconds, with moderation
- **AI commentary:** instant template line, upgraded by Gemini when available
- **Ask the match:** answers from stored data, with voice input on supported browsers
- **Innings summary:** headline and three highlights
- **Offline scorecard:** installable app showing the last loaded score
- **Roles:** fan and admin, enforced on the server

## Architecture

```mermaid
flowchart LR
    User[Browser] --> Worker[Cloudflare Worker]
    Worker --> API[FastAPI on Emergent]
    API --> DB[(MongoDB)]
    Sim[Ball simulator] --> DB
    Sim --> Hub[WebSocket hub]
    Hub --> Worker
    API --> AI[Gemini]
```

The hosting does not route `/ws` directly, so a Cloudflare Worker maps `/ws` to `/api/ws`.

## Design decisions

- **No lost balls:** each ball has an increasing `seq`. The server subscribes a client, replays balls after `since`, then streams live ones.
- **No invented numbers:** code calculates statistics, AI only words them, and a number check guards the answer.
- **Non-blocking AI:** the feed never waits for commentary.
- **Fair predictions:** locked on the server when the over starts, one per fan, scored once.

## API

| Method | Path |
|---|---|
| GET | `/api/health` |
| POST | `/api/auth/signup`, `/api/auth/login` |
| GET | `/api/matches`, `/api/matches/:id/balls?since=<seq>` |
| POST | `/api/matches/:id/predictions`, `/chat`, `/ask` |
| GET | `/api/matches/:id/leaderboard` |
| POST | `/api/matches/:id/simulate` (admin only) |
| WS | `/ws?matchId=demo&since=<seq>` |

## Run locally

Create `backend/.env` (never commit it) with `MONGO_URL`, `DB_NAME`, `CORS_ORIGINS`, `JWT_SECRET`, `JWT_EXPIRE_DAYS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME`, `LLM_API_KEY`, `LLM_PROVIDER`, `LLM_MODEL`, `LLM_RPM` and `LLM_RPD`. Set `REACT_APP_BACKEND_URL` in `frontend/.env`.

```bash
cd backend && pip install -r requirements.txt && uvicorn server:app --port 8001
cd frontend && yarn install && yarn start   # second terminal
```

Tests are in `backend/tests`. Several need a running deployment.

## How I used AI

I developed the app using Emergent and AI-assisted tools for implementation, guidance, and debugging. During testing, I identified missing commentary on certain balls and fixed the issue. A subsequent code review helped uncover a prediction-scoring bug after restarts, which was resolved and verified with a test. A load test showed `/ws` was unreachable on the hosting, solved with the Worker.

## Known limits

- The WebSocket hub runs in one process. Scaling out would need Redis pub/sub.
- Gemini's free tier has a daily limit. After it, non-AI fallbacks are used.
