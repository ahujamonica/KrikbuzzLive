# Architecture

```mermaid
flowchart LR
    Browser --> Worker[Cloudflare Worker]
    Worker --> API[FastAPI]
    Sim[Ball simulator] --> DB[(MongoDB)]
    Sim --> Hub[WebSocket hub]
    API --> DB
    Hub --> Worker
    API --> AI[Gemini]
```

## Ball flow
1. `simulator.py` creates a ball every 2 seconds, gives it the next `seq` and saves it.
2. `hub.py` sends it to every connected client.
3. Predictions for a finished over are scored.
4. `commentary.py` adds a template line, then an AI line when available.

## Reconnect
The client sends its last `seq` as `since`. `matches.py` subscribes it first, replays later balls from MongoDB, then streams live ones. The client ignores any `seq` it has already seen.

## AI safety
`stats.py` calculates the numbers, `ask.py` has the AI word them, and a number check rejects others.

## Scaling limit
The hub lives in one process. More instances would need Redis pub/sub and only one simulator.
