# deepseek-in-roblox

a windows-side roblox ai experiment. the ai account is controlled from a normal roblox desktop client; this repository starts with the model/chat layer.

## phase 1: terminal chat

phase 1 connects the local python app to openrouter, loads the character prompt from `prompts/system.txt`, and keeps conversation history for the current terminal session.

this phase does **not** read roblox chat, send roblox chat, or control the avatar yet. those integrations will be developed separately using normal client interaction and supported interfaces.

## requirements

- windows 11
- python 3.14+
- [uv](https://docs.astral.sh/uv/)
- an openrouter api key
- access to the configured model (free model availability and limits can change)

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

4. put your openrouter key in `.env`. the default model is:

   ```text
   cognitivecomputations/dolphin-mistral-24b-venice-edition:free
   ```

5. start the chat:

   ```powershell
   uv run deepseek-in-roblox
   ```

   alternatively:

   ```powershell
   uv run python -m deepseek_in_roblox
   ```

## terminal commands

- `/reset` starts a fresh conversation without restarting the app.
- `/help` shows the available commands.
- `/exit` closes the app.
- `ctrl+c` also exits.

conversation history currently lives only in memory and is cleared when the app closes.

## configuration

| variable | purpose |
| --- | --- |
| `OPENROUTER_API_KEY` | your private openrouter key |
| `OPENROUTER_MODEL` | model identifier; defaults to the dolphin free model above |
| `OPENROUTER_BASE_URL` | api base url; defaults to `https://openrouter.ai/api/v1` |
| `SYSTEM_PROMPT_PATH` | prompt file; defaults to `prompts/system.txt` |

never commit `.env`, api keys, passwords, or account tokens. `.env` is ignored by git; `.env.example` contains placeholders only.

## project status

- [x] phase 1 foundation: openrouter terminal chat
- [ ] phase 2: local bridge service and message transport
- [ ] phase 3: roblox-side observation and chat integration
- [ ] phase 4: avatar control and game awareness
