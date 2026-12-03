# Creative Workspaces

Creative workspaces add a filesystem-backed project directory around the existing CreativeProject domain model. The existing project serialization format is preserved in project.json; a separate workspace.json manifest records the workspace schema, project identity, and department directories.

## Create a workspace

Use the public Creative namespace:

    from idiot import creative

    project = creative.CreativeProject(
        title="Gaalam",
        format="film",
    )

    workspace = creative.CreativeWorkspace.create(
        project,
        "Gaalam",
        departments=creative.FILM_DEPARTMENTS,
    )

Creation refuses to use a non-empty directory. This prevents an existing project or unrelated files from being overwritten.

The film department template creates these directories:

- assets
- audio
- backgrounds
- characters
- certification
- exports
- logo
- lyrics
- music
- postproduction
- prerelease
- release
- scenes
- screenplay
- titles
- video

General creative projects can use creative.DEFAULT_DEPARTMENTS or provide their own safe relative department paths.

## Save and reopen

Changes to the domain project are persisted by calling save():

    character = project.add_character(
        creative.Character(name="Mira", description="Engineer")
    )
    workspace.save()

Reopen the workspace in another process:

    workspace = creative.CreativeWorkspace.open("Gaalam")
    project = workspace.project

reload() replaces the workspace's in-memory project with the saved project document:

    workspace.reload()

## Persistence and safety

- project.json uses the existing Creative project serialization and migration rules; the workspace layer does not introduce a competing project model.
- workspace.json has its own independent workspace schema version.
- Project IDs in the manifest must match the serialized project.
- Department paths must be relative and cannot escape the workspace directory.
- Creation refuses non-empty directories, and saving refuses to overwrite a different project identity.
- JSON stores metadata and asset references. Media binaries remain external files managed through Creative asset storage.
- Project and manifest files are written using temporary files and atomic replacement individually. A process interruption between the two replacements can leave a mismatched pair; reopening detects the mismatch rather than silently accepting it.

This workspace API is the persistence foundation. Higher-level authoring factories and visual workspaces build on it without changing from idiot import creative.


## Root film catalogue

A developer can maintain one root-level `film.json` for all films in a Creative root. The catalogue contains only the designer-facing film names and their relative project folders:

    {
      "films": {
        "Gaalam": "Gaalam",
        "LTX Test": "LTX_Test"
      }
    }

Create the project folder first, then register it:

    from pathlib import Path
    from idiot import creative

    root = Path("CreativeProjects")
    project = creative.CreativeProject(title="Gaalam", format="film")
    creative.CreativeWorkspace.create(
        project,
        root / "Gaalam",
        departments=creative.FILM_DEPARTMENTS,
    )

    catalogue = creative.FilmCatalog(root)
    catalogue.register("Gaalam", "Gaalam")

The designer-facing lookup is read-only:

    film_folder = catalogue.resolve("Gaalam")
    workspace = creative.CreativeWorkspace.open(film_folder)

If the name is not present, `resolve()` raises `FilmNotFoundError`. A registered folder that has gone missing raises `FileNotFoundError`. The catalogue never creates a film or its folder during lookup or registration.

The web application must call a Python backend endpoint to perform this lookup; browser code must not read the server filesystem directly. The backend can translate `FilmNotFoundError` into an HTTP 404 response and, when found, initialize the workspace and report progress to the browser.

The catalogue writes `film.json` using a temporary file and atomic replacement. Film folder paths must be relative and resolve inside the catalogue root. Unregistering removes only the catalogue entry; it does not delete project data.


## Character profiles

Creative characters retain their stable identity and existing screenplay description,
and can now carry structured canonical profile fields for the Character Studio:

- `appearance`: physical and visual description used as the character's visual brief
- `personality`: temperament and defining traits
- `background`: history and context
- `role`: narrative function in the production
- `behaviour`: mannerisms and observable behaviour

These fields are plain text domain data. They do not require an image-generation
provider or a user interface, and they are saved with the project. The project
document schema is now version 9; older supported project documents remain readable.

```python
from idiot import creative

project = creative.CreativeProject(title="Gaalam", format="film")
character = project.add_character(creative.Character(
    name="Mira",
    description="Lead engineer",
    appearance="Short dark hair, practical clothing",
    personality="Observant and decisive",
    background="Former railway systems engineer",
    role="Protagonist",
    behaviour="Studies a room before speaking",
))
```

The same fields are available through `CreativeService.add_character()`.


## Character Studio proposals and versions

Use `CharacterProfileStudio` to propose profile edits without changing the
canonical character. Preview a proposal, then explicitly accept or reject it.
Accepted profiles are versioned; restoring an earlier version creates a new
version rather than deleting history.

```python
from idiot import creative

project = creative.CreativeProject(title="Gaalam", format="film")
character = project.add_character(creative.Character(
    name="Mira",
    appearance="Short dark hair, practical clothing",
))

studio = creative.CharacterProfileStudio(
    project,
    state_path="Gaalam/characters/character-studio.json",
)
proposal = studio.propose(
    character.character_id,
    appearance="Short dark hair, weathered field jacket",
    personality="More guarded after the midpoint",
)
preview = studio.preview(proposal.proposal_id)
# Inspect preview before making it canonical.
studio.accept(proposal.proposal_id)
# Or call studio.reject(proposal.proposal_id) instead.
studio.restore(character.character_id, version=1)
```

Only profile text fields can be proposed. Identity fields such as character name
and ID are not changed by this workflow. Pending proposals are protected against
stale revisions and out-of-band profile edits. If `state_path` is omitted,
proposal and version history exists only for the lifetime of the studio instance.
When supplied, the JSON sidecar persists history and proposals independently of
the main project document.
