"""Minimal synthetic adapter demonstrating the UEIF authoring SDK.

This adapter performs no EDA operation. It is a safe reference for interface shape,
explicit registration and lifecycle behavior; replace its in-memory methods with a
trusted host/provider integration in a real adapter.
"""
from idiot.eda import AdapterBase, EDARequest, ToolCapabilities


class ExampleAdapter(AdapterBase):
    """Synthetic adapter that accepts one illustrative operation."""

    def __init__(self):
        super().__init__(ToolCapabilities(
            adapter_id="example.synthetic",
            adapter_version="1.0.0",
            tool_name="Synthetic Example",
            tool_version="0",
            operations=("inspect_example",),
            input_formats=("application/json",),
            output_formats=("application/json",),
            metadata={"example": True, "execution": "synthetic"},
        ))
        self._jobs = {}
        self._next_job = 1

    def validate(self, request: EDARequest) -> None:
        super().validate(request)
        # Add provider-specific checks here. Keep this method side-effect free.

    def submit(self, request: EDARequest) -> str:
        self.validate(request)
        job_id = "example-job-{}".format(self._next_job)
        self._next_job += 1
        self._jobs[job_id] = "queued"
        return job_id

    def status(self, job_id: str) -> str:
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job_id must be a non-empty string")
        return self._jobs[job_id.strip()]

    def cancel(self, job_id: str) -> bool:
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job_id must be a non-empty string")
        normalized_id = job_id.strip()
        state = self.status(normalized_id)
        if state != "queued":
            return False
        self._jobs[normalized_id] = "cancelled"
        return True
