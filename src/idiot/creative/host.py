"""Application-facing orchestration for Creative character workspaces.

The controller connects character creation and the provider-neutral runtime.
It deliberately leaves layout, rendering, navigation, and persistence to the
application that implements the CharacterHostAdapter.
"""


class CharacterWorkspaceController:
    """Coordinate character creation, session activation, and authoring actions.

    Creating a character through this controller immediately opens its runtime
    session. The configured host receives the runtime callback and can focus its
    character surface.

    The controller does not persist the project. The owning application remains
    responsible for saving its CreativeWorkspace after domain changes.
    """

    def __init__(self, project, creative_service, runtime):
        from .models import CreativeProject
        from .runtime import CharacterRuntime
        from .service import CreativeService

        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        if not isinstance(creative_service, CreativeService):
            raise TypeError("creative_service must be a CreativeService instance")
        if not isinstance(runtime, CharacterRuntime):
            raise TypeError("runtime must be a CharacterRuntime instance")
        if runtime.project is not project:
            raise ValueError("runtime must use the controller project")

        self.project = project
        self.creative_service = creative_service
        self.runtime = runtime

    def create_character(self, name, description="", **profile):
        """Create a character and immediately activate its authoring session."""
        character = self.creative_service.add_character(
            self.project, name, description, **profile
        )
        return self.runtime.open_session(character.character_id)

    def open_character(self, character_id):
        """Activate an existing character in the host surface."""
        return self.runtime.open_session(character_id)

    def refresh(self):
        """Return the latest canonical snapshot for the active character."""
        return self.runtime.refresh_session()

    def propose(self, **changes):
        """Create a reviewable profile proposal; canonical data is unchanged."""
        return self.runtime.propose(**changes)

    def preview(self, proposal_id):
        """Return a non-canonical preview for a pending proposal."""
        return self.runtime.preview(proposal_id)

    def accept(self, proposal_id):
        """Accept a proposal and return the refreshed host snapshot."""
        return self.runtime.accept(proposal_id)

    def reject(self, proposal_id):
        """Reject a proposal and return the current canonical snapshot."""
        return self.runtime.reject(proposal_id)

    def restore(self, version):
        """Restore an earlier accepted profile version."""
        return self.runtime.restore(version)
