# Purple Idiot Studio (local UI)

Purple Idiot Studio is a local browser-based workspace backed by the existing Creative domain services.

## Install and launch

Install the optional UI dependencies:

```bash
pip install "purple-idiot[studio]"
```

Start the local application:

```bash
purple-idiot-studio
```

The launcher binds only to `127.0.0.1`, selects an available port, and opens the local URL in the default browser. Stop it with Ctrl+C in the terminal.

## Character Studio workflow

- A local Creative film project is created on first launch and reopened on later launches.
- Project data is stored under `~/.purpleidiot/studio/default` (or the explicit `data_dir` passed to `create_app`).
- Create a character from the prompt panel; the new character is immediately activated.
- Open existing characters from the active-character selector.
- Edit profile fields as proposals. The canonical profile is unchanged until a proposal is accepted.
- Preview, accept or reject pending proposals.
- Restore an earlier profile version. A restore is recorded as a new revision.
- Project data and character profile history are persisted locally.

The Character Studio API is exposed under `/api`; `/health` reports local service health. The frontend uses the API and does not directly mutate Creative domain objects.

## Provider boundary and current limitations

Image generation is intentionally not connected in this increment. The preview area displays the canonical character profile and clearly indicates that visual generation requires a configured provider. Negative prompts, mood presets and visual sliders are not yet persisted as canonical profile fields.

Storyboards, Media Lab and Asset Library remain future work. FastAPI and Uvicorn are optional; the core Purple Idiot install remains dependency-free.

The server is loopback-only by default. Do not change the bind address to expose it to a network without adding authentication and an explicit security review.
