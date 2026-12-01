from .models import CreativeProject, Scene


class CreativeService:
    def __init__(self, ai_service=None):
        self.ai = ai_service

    def create_project(self, title: str, *, format="screenplay"):
        return CreativeProject(title=title, format=format)

    def add_scene(self, project: CreativeProject, heading: str, content: str):
        return project.add_scene(Scene(heading=heading, content=content))

    def draft_scene(self, project: CreativeProject, brief: str, *, heading="Draft Scene"):
        if self.ai is None:
            from ..exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("Creative requires an AI service")
        response = self.ai.generate_text(
            brief,
            system_prompt=(
                "You are a professional creative development assistant. "
                "Return a coherent scene draft suitable for the requested project format."
            ),
            metadata={"project_id": project.project_id, "project_format": project.format},
        )
        scene = Scene(
            heading=heading,
            content=response.text,
            metadata={"provider": response.provider, "model": response.model},
        )
        return project.add_scene(scene)
