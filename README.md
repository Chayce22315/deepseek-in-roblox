# deepseek-in-roblox

a windows-side roblox ai experiment. the ai account is controlled from a normal roblox desktop client; this repository starts with the model/chat layer.

## phase 1: terminal chat

phase 1 connects the local python app to openrouter, loads the character prompt from `prompts/system.txt`, and keeps conversation history for the current terminal session.

## phase 2: local companion bridge

phase 2 adds a local-only web chat panel and websocket connection to the python brain.

```powershell
uv run deepseek-roblox-bridge
```

open [http://127.0.0.1:8765](http://127.0.0.1:8765) on the same pc.

## phase 3: desktop controls and vision

the controller uses ordinary windows keyboard and mouse input against the visible Roblox Player window. it verifies the window's owning executable and exact foreground handle before sending input. it does not inspect game memory, inject code, or access private game state.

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

check for the Roblox window:

```powershell
uv run deepseek-roblox-control status
```

capture and inspect one screenshot:

```powershell
uv run deepseek-roblox-observe
```

the observer extracts visible chat messages whose sender username begins with `myrival` or `iamtimmyinaalt`. screenshots are sent to OpenRouter for image understanding and are not saved locally.

## phase 4: autonomous gameplay

the model can now choose one bounded action from each screenshot and let the controller execute it through normal windows input.

start with 20 decisions and approval required for chat replies:

```powershell
uv run deepseek-roblox-play
```

you can change the high-level goal:

```powershell
uv run deepseek-roblox-play --goal "explore the lobby and look for useful objects"
```

increase the action cycle count:

```powershell
uv run deepseek-roblox-play --steps 50
```

run until manually stopped:

```powershell
uv run deepseek-roblox-play --steps 0
```

allow replies to the two observed usernames without terminal approval:

```powershell
uv run deepseek-roblox-play --auto-chat
```

### agent limits

- one action per screenshot and decision cycle;
- movement key holds are limited to 0.8 seconds per decision;
- camera moves are limited to 120 pixels per axis per decision;
- zoom actions are limited to 20 wheel steps;
- equipment is limited to slots 1, 2, and 3;
- chat replies are limited to newly visible messages from usernames beginning with `myrival` or `iamtimmyinaalt`;
- replies are limited to 160 characters before the Roblox controller applies its own 180-character cap;
- chat replies require terminal approval by default;
- press `ctrl+c` in the terminal to stop; all held inputs are released.

before launch, put DeepseekGotFluffed in the private server, open the in-game chat panel with `/`, and click the game area so the chat input is not focused. keep the Roblox window visible and do not use the keyboard or mouse while the agent runs.

the model never gets arbitrary keyboard access, shell access, or a way to execute scripts. screenshot contents and chat messages are untrusted data. the agent uses only the allow-listed controls above.

**roblox integration boundary:** this tool does not intercept chat traffic, scrape client memory, inject code, or bypass Roblox privacy or age-based communication settings. it uses the visible game window and the normal chat UI available to the logged-in account. because the test is in someone else's experience, we cannot install our own experience scripts there.

**privacy:** screenshots of the game window are sent to OpenRouter and the model provider selected for each request. use automated screenshot polling only when you are comfortable sharing the visible game screen with that service.

### chat commands

while the agent is running, send commands in the visible Roblox chat from a username beginning with `myrival` or `iamtimmyinaalt`. direct commands are handled locally after chat recognition:

- `follow me` or `come here`: keep following the visible sender avatar
- `stop`, `freeze`, or `wait`: stop and remain still until another command
- `forward`, `back`, `left`, `right`: short movement burst
- `forward 0.7s`: movement duration, capped at 0.8 seconds
- `jump`, `interact`, `look left`, `look right`, `zoom`, `equip 1`: direct controls
- gameplay instructions such as `go to the purple mat`: passed to the visual planner as a priority goal

the default pause between decisions is 1.5 seconds (minimum 1 second). openrouter free-model response time and availability still affect reaction time; the shorter pause does not make a slow provider respond faster.

## requirements

- windows 11
- python 3.14+
- [uv](https://docs.astral.sh/uv/)
- an openrouter api key
- available free model providers (free capacity and rate limits can change)

## setup

```powershell
git pull origin main
uv sync
```

your local `.env` contains the OpenRouter key and is ignored by git. the default model is `openrouter/free`, which selects an available free text or vision model.

## commands

- `uv run deepseek-in-roblox` starts terminal chat.
- `uv run deepseek-roblox-bridge` starts the local companion chat page.
- `uv run deepseek-roblox-control status` checks for the Roblox Player window.
- `uv run deepseek-roblox-observe` captures and inspects one screenshot.
- `uv run deepseek-roblox-play` starts autonomous bounded gameplay.

never commit `.env`, api keys, passwords, or account tokens.
