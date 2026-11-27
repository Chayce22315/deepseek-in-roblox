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

4. send a message. responses stream into the panel. use **copy reply** to copy an answer, then manually send it through Roblox's normal chat if that chat is available to the accounts.

the server binds only to `127.0.0.1`; it is not exposed to your lan or the public internet. the api key stays in the python process and is never sent to the browser. the websocket rejects browser origins other than localhost.

**roblox integration boundary:** this companion does not read, scrape, or automate the Roblox client's chat, does not inject code into the client, and does not send messages into an experience. because this experiment is running inside someone else's experience, we cannot install our own experience scripts there. use Roblox's normal chat controls and respect its filtering, privacy settings, and age-based permissions.

## requirements

- windows 11
- python 3.14+
- [uv](https://docs.astral.sh/uv/)
- an openrouter api key
- availability of free model providers (free capacity and rate limits can change)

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

4. put your openrouter key in `.env`. the default model is `openrouter/free`, OpenRouter's free-model router. it chooses an available free text model for each request, so the underlying model may vary between replies. the character prompt remains the same.

## terminal commands

- `uv run deepseek-in-roblox` starts the original terminal chat.
- `uv run deepseek-roblox-bridge` starts the local companion web app.
- `/reset` starts a fresh terminal conversation.
- `/help` shows terminal commands.
- `/exit` closes the terminal app.
- `ctrl+c` stops either app.

conversation history lives in memory while the server is running and clears when it stops.

## configuration

| variable | purpose |
| --- | --- |
| `OPENROUTER_API_KEY` | your private openrouter key |
| `OPENROUTER_MODEL` | model identifier; defaults to `openrouter/free` |
| `OPENROUTER_BASE_URL` | api base url; defaults to `https://openrouter.ai/api/v1` |
| `SYSTEM_PROMPT_PATH` | prompt file; defaults to `prompts/system.txt` |

`openrouter/free` is a zero-priced router, but free capacity is rate-limited and can vary. this project does not intentionally fall back to a paid model.

never commit `.env`, api keys, passwords, or account tokens. `.env` is ignored by git; `.env.example` contains placeholders only.

## project status

- [x] phase 1: openrouter terminal chat
- [x] phase 2: local websocket bridge and companion chat panel
- [ ] phase 3: evaluate supported roblox-side integration options
- [ ] phase 4: game awareness and avatar control within permitted interfaces
