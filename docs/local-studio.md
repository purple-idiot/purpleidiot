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

The Character Studio API is exposed under `/api`; `/health` reports local service health. The frontend uses the API and does not directly mutate Creative domain objects. Visual proposal endpoints create and list character visual proposals, serve staged and approved candidate previews from the local host, and accept or reject candidates. The Character Studio page includes a visual-reference panel for entering a brief, generating up to four candidates, previewing them, and explicitly approving or rejecting each staged candidate. Candidate bytes remain in a private local staging directory until approval; approval moves validated bytes into Creative asset storage and associates the asset with the character. The workflow is available only when the host supplies an explicitly configured image provider to `create_app(data_dir, ai_service=...)`; the default launcher does not bundle or configure a provider. Image-conditioned variation controls and automatic retention scheduling are not yet available.

## Developer console and diagnostics

- Open **DEV CONSOLE** from the top bar to inspect runtime failures without leaving the workspace.
- Each captured entry shows the concrete exception name, original message, local time, operation route and HTTP status when available.
- The console captures failed Studio API requests, browser runtime errors and unhandled promise rejections. It keeps the latest 100 entries in the current browser session; clearing or reloading the page clears this in-memory history.
- The console can be collapsed and reopened; errors automatically open it so they are not missed.
- Unexpected Python exceptions are logged by the local server with their full traceback. The browser console intentionally shows the typed exception and message, not a replacement generic error.
- HTTP status codes remain transport metadata; the Python exception identity is preserved in the response payload.

## Provider boundary and current limitations

Image generation is intentionally not connected in this increment. The preview area displays the canonical character profile and clearly indicates that visual generation requires a configured provider. Negative prompts, mood presets and visual sliders are not yet persisted as canonical profile fields.

Storyboards, Media Lab and Asset Library remain future work. FastAPI and Uvicorn are optional; the core Purple Idiot install remains dependency-free.

The server is loopback-only by default. Do not change the bind address to expose it to a network without adding authentication and an explicit security review.
