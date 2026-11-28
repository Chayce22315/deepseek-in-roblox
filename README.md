# deepseek-in-roblox

a windows-side roblox ai experiment. the ai account is controlled from a normal roblox desktop client; this repository starts with the model/chat layer.

## phase 1: terminal chat

phase 1 connects the local python app to openrouter, loads the character prompt from `prompts/system.txt`, and keeps conversation history for the current terminal session.

## phase 2: local companion bridge

phase 2 adds a local-only web chat panel and websocket connection to the python brain.

1. pull the latest changes and sync dependencies:

   ```powershell
   git pull origin main
   uv sync
   ```

2. start the local bridge:

   ```powershell
   uv run deepseek-roblox-bridge
   ```

3. open [http://127.0.0.1:8765](http://127.0.0.1:8765) in a browser on the same pc.

the server binds only to `127.0.0.1`; it is not exposed to your lan or the public internet. the api key stays in the python process and is never sent to the browser.

## phase 3: desktop controls and vision groundwork

the controller uses ordinary windows keyboard and mouse input against the visible Roblox desktop client. it does not inspect or modify Roblox process memory, inject code, or access private game state.

### controls

| action | input |
| --- | --- |
| forward / backward / left / right | `w` / `s` / `a` / `d` |
| jump | `space` |
| open chat | `/` |
| send chat message | type text, then `enter` |
| interact | `e` |
| equip item | `1`, `2`, or `3` only |
| zoom toward first person | scroll wheel up |
| rotate camera | hold right mouse while moving the cursor |

### controller smoke tests

first, make sure the Roblox desktop client is open.

find the window without sending any input:

```powershell
uv run deepseek-roblox-control status
```

try a short movement:

```powershell
uv run deepseek-roblox-control move forward 0.4
```

other bounded tests:

```powershell
uv run deepseek-roblox-control jump
uv run deepseek-roblox-control interact
uv run deepseek-roblox-control equip 1
uv run deepseek-roblox-control zoom 24
uv run deepseek-roblox-control look 120 0
uv run deepseek-roblox-control chat "hello from deepseek"
```

the action commands bring the Roblox window to the foreground before sending input. movement holds are limited to 1.5 seconds, camera moves to 450 pixels per axis, equipment slots to 1–3, and chat to 180 characters with a two-second cooldown. the controller only sends input to the Roblox window.

to stop any running command, press `ctrl+c`. movement and mouse holds are released in cleanup handlers.

### visual inspection

```powershell
uv run deepseek-roblox-observe
```

this focuses Roblox, opens the in-game chat with `/`, captures one screenshot, and sends that image to OpenRouter's `openrouter/free` router for visual analysis. the router selects a free model that supports image understanding. screenshot bytes are handled in memory and are not written to disk.

the observer reports the scene and only extracts visible chat messages whose sender username begins with `myrival` or `iamtimmyinaalt`. unreadable messages are not guessed.

**privacy:** screenshots of the game window are sent to OpenRouter and the model provider selected for that request. use visual inspection only when you are comfortable sharing the visible game screen with that service.

**roblox integration boundary:** this companion does not intercept chat traffic, scrape client memory, inject code into Roblox, or bypass privacy or age-based communication settings. it uses the same visible window, keyboard, mouse, and Roblox chat interface available to the logged-in account. because the test is in someone else's experience, we cannot install our own experience scripts there.

## requirements

- windows 11
- python 3.14+
- [uv](https://docs.astral.sh/uv/)
- an openrouter api key
- available free model providers (free capacity and rate limits can change)

## setup

1. clone the repository and open powershell in its folder.
2. install dependencies:

   ```powershell
   uv sync
   ```

3. create your local environment file if you do not already have one:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

4. put your openrouter key in `.env`. the default model is `openrouter/free`. it chooses a free text or vision model for each request based on the input features, so the underlying model may vary between replies.

## commands

- `uv run deepseek-in-roblox` starts terminal chat.
- `uv run deepseek-roblox-bridge` starts the local companion chat page.
- `uv run deepseek-roblox-control status` checks for the Roblox window.
- `uv run deepseek-roblox-observe` captures and inspects one game screenshot.

conversation history currently lives in memory and is cleared when the process closes.

## configuration

| variable | purpose |
| --- | --- |
| `OPENROUTER_API_KEY` | your private openrouter key |
| `OPENROUTER_MODEL` | model identifier; defaults to `openrouter/free` |
| `OPENROUTER_BASE_URL` | api base url; defaults to `https://openrouter.ai/api/v1` |
| `SYSTEM_PROMPT_PATH` | prompt file; defaults to `prompts/system.txt` |

`openrouter/free` is a zero-priced router, but free capacity and rate limits can vary. this project does not intentionally fall back to a paid model.

never commit `.env`, api keys, passwords, or account tokens. `.env` is ignored by git; `.env.example` contains placeholders only.

## project status

- [x] phase 1: openrouter terminal chat
- [x] phase 2: local websocket companion chat
- [x] phase 3 groundwork: bounded desktop input and screenshot vision
- [ ] phase 4: connect the model to the controller tools for autonomous gameplay
