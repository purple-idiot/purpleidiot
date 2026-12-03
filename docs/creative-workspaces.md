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
