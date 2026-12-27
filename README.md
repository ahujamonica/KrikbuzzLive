# 🏏 Krikbuzz Live

A real-time cricket match centre. A simulated T20 match runs ball by ball, with live scores, predictions, fan chat and AI features.

**Live app:** https://krikbuzz-auth.emergent.host
**Frontend mirror:** https://krikbuzz-live-phi-gules.vercel.app (uses the same backend)

> **WebSocket note:** on the live app, connect to `/api/ws`. The hosting does not route `/ws`, although the backend defines both paths.

## Features

- **Live match:** score, wickets, overs (legal balls only), run rate and ball-by-ball feed
- **Reconnect replay:** missed balls arrive in order. Try the **Test reconnect** button
- **Predictions:** guess the next over's runs (10 points exact, 3 adjacent), with a leaderboard
- **Fan chat:** 5 messages per 10 seconds, with abuse moderation
- **AI commentary:** an instant template line, upgraded by AI when available
- **Ask the match:** answers from stored match data, with voice input on supported browsers
- **Innings summary:** a headline and three highlights
- **Offline scorecard:** installable app that shows the last loaded score
- **Roles:** fan and admin, enforced on the server

## Architecture

```mermaid
flowchart LR
    Sim[Ball simulator] --> DB[(MongoDB)]
    Sim --> Hub[WebSocket hub]
    Hub --> Web[React app]
    Web -->|REST| API[FastAPI]
    API --> DB
    API --> AI[Gemini]
```

**Stack:** React, FastAPI, MongoDB, native WebSockets, Gemini.

## Key design decisions

**No lost balls.** Every ball has an increasing `seq`, unique per match. On connect, the server subscribes the client first, replays balls after `since` from the database, then streams live ones.

**No invented numbers.** Code calculates the statistics. The AI only words them, and a number check rejects anything else. Questions the data cannot answer are refused.

**The feed never waits for AI.** Commentary is generated in the background. If Gemini is slow or out of quota, the template line stays.

**Fair predictions.** Picks lock on the server when the over starts, with one pick per fan per over, scored once.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check |
| POST | `/api/auth/signup`, `/api/auth/login` | Returns a token and user |
| GET | `/api/matches` | List matches |
| GET | `/api/matches/:id/balls?since=<seq>` | Balls after `seq` |
| POST | `/api/matches/:id/predictions` | Submit a prediction |
| GET | `/api/matches/:id/leaderboard` | Leaderboard |
| POST | `/api/matches/:id/chat` | Send a message |
| POST | `/api/matches/:id/ask` | Ask the match |
| POST | `/api/matches/:id/simulate` | Admin only |
| WS | `/api/ws?matchId=demo&since=<seq>` | Live balls |

## Run locally

Create `backend/.env` (never commit it):

| Variable | Purpose |
|---|---|
| `MONGO_URL`, `DB_NAME` | Database |
| `CORS_ORIGINS` | Allowed origins |
| `JWT_SECRET`, `JWT_EXPIRE_DAYS` | Login tokens |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` | Admin account |
| `LLM_API_KEY`, `LLM_PROVIDER`, `LLM_MODEL` | AI provider |
| `LLM_RPM`, `LLM_RPD` | AI call limits (12 and 480 on the live app) |

Set `REACT_APP_BACKEND_URL` in `frontend/.env`.

```bash
# backend
cd backend
pip install -r requirements.txt
uvicorn server:app --port 8001

# frontend (second terminal)
cd frontend
yarn install
yarn start
```

Tests are in `backend/tests`. Several call a running deployment, so set the target URL before running them.

## Load test

50 WebSocket clients against the live app on `/api/ws`: **50 connected, 0 missed balls, 0.14 s widest gap between clients.** This measures the spread between clients, not server-to-phone delay.

## How I used AI

I developed the app using Emergent and AI-assisted tools for implementation, guidance, and debugging. During testing, I identified missing commentary on certain balls and fixed the issue. A subsequent code review helped uncover a prediction-scoring bug after restarts, which was resolved and verified with a test.

## Known limits

- `/ws` is not routed on the live hosting.
- The WebSocket hub lives in one process. Scaling out would need Redis pub/sub.
- Gemini's free tier has a daily limit. After it, commentary and answers use non-AI fallbacks, and moderation uses the word list only.
