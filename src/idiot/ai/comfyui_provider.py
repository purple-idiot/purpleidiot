"""Local ComfyUI adapter for the provider-neutral image-generation contract.

The first implementation is loopback-only, synchronous, dependency-free, and
uses named workflow profiles. It never follows HTTP redirects or accepts
provider-supplied arbitrary URLs/filesystem paths.
"""
import ipaddress
import re
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from threading import BoundedSemaphore
from typing import Mapping, Optional, Tuple

from .contracts import freeze_json_value, thaw_json_value
from .image_generation import GeneratedImage, ImageGenerationResponse
from .image_runtime import ImageModelProfile, HardwareCapabilities, select_model_profile


class ComfyUIProviderError(RuntimeError):
    """Sanitized local ComfyUI adapter failure."""


class ComfyUIProviderTimeout(ComfyUIProviderError):
    """A ComfyUI request or generation exceeded its configured deadline."""


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class WorkflowInputBinding:
    """A fixed workflow node/input pair populated by a generation request."""
    node_id: str
    input_name: str

    def __post_init__(self):
        for name in ("node_id", "input_name"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))


@dataclass(frozen=True)
class ComfyUIWorkflowProfile:
    """A host-supplied, versioned ComfyUI API workflow and its safe bindings."""
    profile_id: str
    model_id: str
    workflow: Mapping
    positive_prompt: WorkflowInputBinding
    output_node_id: str
    backend: str = "cuda"
    negative_prompt: Optional[WorkflowInputBinding] = None
    width: Optional[WorkflowInputBinding] = None
    height: Optional[WorkflowInputBinding] = None
    count: Optional[WorkflowInputBinding] = None
    reference_image_bindings: Tuple[WorkflowInputBinding, ...] = field(default_factory=tuple)
    supports_reference_images: bool = False

    def __post_init__(self):
        for name in ("profile_id", "model_id", "output_node_id", "backend"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", self.profile_id):
            raise ValueError("profile_id must be a safe provider identifier")
        if not isinstance(self.positive_prompt, WorkflowInputBinding):
            raise TypeError("positive_prompt must be a WorkflowInputBinding")
        if not isinstance(self.workflow, Mapping) or not self.workflow:
            raise TypeError("workflow must be a non-empty mapping")
        if not isinstance(self.supports_reference_images, bool):
            raise TypeError("supports_reference_images must be a boolean")
        references = tuple(self.reference_image_bindings)
        if any(not isinstance(item, WorkflowInputBinding) for item in references):
            raise TypeError("reference_image_bindings must contain WorkflowInputBinding instances")
        workflow = freeze_json_value(self.workflow)
        if not isinstance(workflow, Mapping):
            raise TypeError("workflow must be a JSON object")
        for node_id, node in workflow.items():
            if not isinstance(node, Mapping) or not isinstance(node.get("inputs"), Mapping):
                raise ValueError("workflow node {} must contain an inputs object".format(node_id))
        if self.output_node_id not in workflow:
            raise ValueError("output_node_id does not exist in workflow")
        bindings = (
            self.positive_prompt, self.negative_prompt, self.width,
            self.height, self.count,
        ) + references
        for binding in bindings:
            if binding is None:
                continue
            if not isinstance(binding, WorkflowInputBinding):
                raise TypeError("workflow bindings must be WorkflowInputBinding instances")
            node = workflow.get(binding.node_id)
            if node is None or binding.input_name not in node["inputs"]:
                raise ValueError("workflow binding points to a missing node input")
        if self.supports_reference_images and not references:
            raise ValueError("reference-image support requires at least one image input binding")
        if references and not self.supports_reference_images:
            raise ValueError("reference-image bindings require supports_reference_images=True")
        object.__setattr__(self, "workflow", workflow)
        object.__setattr__(self, "reference_image_bindings", references)



def _validate_loopback_url(base_url):
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError("ComfyUI base_url must be a non-empty URL")
    parsed = urllib.parse.urlsplit(base_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("ComfyUI URL must use HTTP or HTTPS and include a host")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("ComfyUI URL must not embed credentials")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("ComfyUI URL must not include a path, query, or fragment")
    host = parsed.hostname.lower()
    is_loopback = host == "localhost"
    try:
        is_loopback = is_loopback or ipaddress.ip_address(host).is_loopback
    except ValueError:
        pass
    if not is_loopback:
        raise ValueError("ComfyUI adapter currently permits loopback endpoints only")
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("ComfyUI URL contains an invalid port")
    netloc = parsed.netloc
    if port is not None and not (1 <= port <= 65535):
        raise ValueError("ComfyUI URL contains an invalid port")
    return "{}://{}".format(parsed.scheme, netloc)


class _ComfyUIHTTPTransport:
    def __init__(self, base_url, *, timeout, max_json_bytes, max_image_bytes, opener=None):
        self.base_url = _validate_loopback_url(base_url)
        self.timeout = timeout
        self.max_json_bytes = max_json_bytes
        self.max_image_bytes = max_image_bytes
        self._opener = opener or urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirectHandler()
        )

    def request_bytes(self, path, *, method="GET", data=None, headers=None, timeout=None, limit=None):
        if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
            raise ComfyUIProviderError("invalid ComfyUI API path")
        request_headers = {"Accept": "application/json"}
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(
            self.base_url + path, data=data, headers=request_headers, method=method,
        )
        try:
            response = self._opener.open(request, timeout=timeout or self.timeout)
        except urllib.error.HTTPError as exc:
            try:
                exc.close()
            except Exception:
                pass
            raise ComfyUIProviderError("ComfyUI returned HTTP {}".format(exc.code)) from None
        except (socket.timeout, TimeoutError):
            raise ComfyUIProviderTimeout("ComfyUI transport request timed out") from None
        except (urllib.error.URLError, OSError):
            raise ComfyUIProviderError("ComfyUI transport request failed") from None
        try:
            status = response.getcode()
            if status is not None and not 200 <= status < 300:
                raise ComfyUIProviderError("ComfyUI returned HTTP {}".format(status))
            max_bytes = self.max_json_bytes if limit is None else limit
            content = response.read(max_bytes + 1)
            if len(content) > max_bytes:
                raise ComfyUIProviderError("ComfyUI response exceeded the configured byte limit")
            return content
        except (socket.timeout, TimeoutError):
            raise ComfyUIProviderTimeout("ComfyUI response timed out")
        except OSError:
            raise ComfyUIProviderError("ComfyUI response could not be read") from None
        except ComfyUIProviderError:
            raise
        except Exception:
            raise ComfyUIProviderError("ComfyUI response could not be read") from None
        finally:
            try:
                response.close()
            except Exception:
                pass

    def request_json(self, path, *, method="GET", payload=None, timeout=None):
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        content = self.request_bytes(
            path, method=method, data=data, headers=headers,
            timeout=timeout, limit=self.max_json_bytes,
        )
        try:
            value = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ComfyUIProviderError("ComfyUI returned malformed JSON") from None
        if not isinstance(value, dict):
            raise ComfyUIProviderError("ComfyUI returned an unexpected JSON shape")
        return value


def _safe_filename(value):
    return (
        isinstance(value, str) and bool(value) and len(value) <= 255
        and value not in (".", "..") and "/" not in value and "\\" not in value
        and not any(ord(character) < 32 or character in ':*?"<>|' for character in value)
    )


def _safe_subfolder(value):
    if not isinstance(value, str) or len(value) > 512:
        return False
    if not value:
        return True
    if value.startswith(("/", "\\")) or "\\" in value:
        return False
    if any(ord(character) < 32 or character in ':*?"<>|' for character in value):
        return False
    parts = value.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def _image_mime_type(content):
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    raise ComfyUIProviderError("ComfyUI returned an unsupported or invalid image")


class ComfyUIImageProvider:
    """ImageGenerationProvider implementation backed by one ComfyUI workflow.

    The host supplies a workflow exported in ComfyUI API format. Each variable
    input is bound explicitly; browser input never selects arbitrary node IDs.
    """

    name = "comfyui"

    def __init__(
        self,
        profile,
        *,
        base_url="http://127.0.0.1:8188",
        request_timeout=10.0,
        overall_timeout=600.0,
        poll_interval=0.5,
        queue_timeout=10.0,
        max_concurrent_generations=1,
        max_response_bytes=20 * 1024 * 1024,
        opener=None,
        clock=time.monotonic,
        sleeper=time.sleep,
    ):
        if not isinstance(profile, ComfyUIWorkflowProfile):
            raise TypeError("profile must be a ComfyUIWorkflowProfile")
        for name, value in (
            ("request_timeout", request_timeout),
            ("overall_timeout", overall_timeout),
            ("poll_interval", poll_interval),
            ("queue_timeout", queue_timeout),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ValueError("{} must be a positive number".format(name))
        if isinstance(max_concurrent_generations, bool) or not isinstance(max_concurrent_generations, int) or max_concurrent_generations < 1:
            raise ValueError("max_concurrent_generations must be a positive integer")
        if isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int) or max_response_bytes < 1:
            raise ValueError("max_response_bytes must be a positive integer")
        self.profile = profile
        self.name = "comfyui-{}".format(profile.profile_id)
        self.supports_reference_images = profile.supports_reference_images
        self.request_timeout = float(request_timeout)
        self.overall_timeout = float(overall_timeout)
        self.poll_interval = float(poll_interval)
        self.queue_timeout = float(queue_timeout)
        self.max_response_bytes = max_response_bytes
        self._transport = _ComfyUIHTTPTransport(
            base_url, timeout=self.request_timeout,
            max_json_bytes=2 * 1024 * 1024,
            max_image_bytes=max_response_bytes,
            opener=opener,
        )
        self._semaphore = BoundedSemaphore(max_concurrent_generations)
        self._clock = clock
        self._sleep = sleeper

    @staticmethod
    def _set_binding(workflow, binding, value):
        if binding is None:
            return
        workflow[binding.node_id]["inputs"][binding.input_name] = value

    def _remaining(self, deadline):
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise ComfyUIProviderTimeout("ComfyUI generation exceeded its overall timeout")
        return min(self.request_timeout, remaining)

    @staticmethod
    def _multipart_image(reference, filename):
        boundary = "----PurpleIdiot{}".format(uuid.uuid4().hex)
        chunks = [
            "--{}\r\n".format(boundary).encode("ascii"),
            ('Content-Disposition: form-data; name="image"; filename="{}"\r\n'.format(filename)).encode("ascii"),
            "Content-Type: {}\r\n\r\n".format(reference.mime_type).encode("ascii"),
            reference.content,
            "\r\n--{}\r\n".format(boundary).encode("ascii"),
            b'Content-Disposition: form-data; name="type"\r\n\r\ninput',
            "\r\n--{}--\r\n".format(boundary).encode("ascii"),
        ]
        return b"".join(chunks), "multipart/form-data; boundary={}".format(boundary)

    def _upload_reference(self, reference, deadline):
        extension = {
            "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
        }[reference.mime_type]
        filename = "purple-idiot-{}.{}".format(uuid.uuid4().hex, extension.lstrip("."))
        body, content_type = self._multipart_image(reference, filename)
        content = self._transport.request_bytes(
            "/upload/image", method="POST", data=body,
            headers={"Content-Type": content_type, "Accept": "application/json"},
            timeout=self._remaining(deadline), limit=1024 * 1024,
        )
        try:
            response = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ComfyUIProviderError("ComfyUI image upload returned malformed JSON") from None
        if not isinstance(response, dict) or not _safe_filename(response.get("name")):
            raise ComfyUIProviderError("ComfyUI image upload returned an invalid file reference")
        if response.get("subfolder", "") not in ("", None) or response.get("type", "input") != "input":
            raise ComfyUIProviderError("ComfyUI image upload returned an unexpected storage location")
        return response["name"]

    def _queue(self, workflow, deadline):
        response = self._transport.request_json(
            "/prompt", method="POST", payload={"prompt": workflow},
            timeout=self._remaining(deadline),
        )
        prompt_id = response.get("prompt_id")
        if not isinstance(prompt_id, str):
            raise ComfyUIProviderError("ComfyUI queue response did not contain a valid prompt ID")
        try:
            if str(uuid.UUID(prompt_id)) != prompt_id:
                raise ValueError("non-canonical UUID")
        except (ValueError, AttributeError):
            raise ComfyUIProviderError("ComfyUI queue response did not contain a valid prompt ID") from None
        return prompt_id

    def _history_entry(self, prompt_id, deadline):
        response = self._transport.request_json(
            "/history/{}".format(urllib.parse.quote(prompt_id, safe="")),
            timeout=self._remaining(deadline),
        )
        entry = response.get(prompt_id)
        if entry is None:
            return None
        if not isinstance(entry, dict):
            raise ComfyUIProviderError("ComfyUI history returned an invalid job record")
        status = entry.get("status")
        if isinstance(status, dict):
            status_name = str(status.get("status_str", "")).lower()
            if status_name in ("error", "failed", "failure"):
                raise ComfyUIProviderError("ComfyUI reported that workflow execution failed")
        return entry

    def _interrupt(self, prompt_id):
        try:
            self._transport.request_json(
                "/interrupt", method="POST", payload={"prompt_id": prompt_id},
                timeout=min(self.request_timeout, 2.0),
            )
        except ComfyUIProviderError:
            pass

    def _wait_for_outputs(self, prompt_id, deadline):
        while True:
            entry = self._history_entry(prompt_id, deadline)
            if entry is not None:
                outputs = entry.get("outputs")
                if isinstance(outputs, dict) and self.profile.output_node_id in outputs:
                    output = outputs[self.profile.output_node_id]
                    if not isinstance(output, dict) or not isinstance(output.get("images"), list):
                        raise ComfyUIProviderError("ComfyUI output node did not return an image list")
                    return output["images"]
                status = entry.get("status")
                if isinstance(status, dict) and status.get("completed") is True:
                    raise ComfyUIProviderError("ComfyUI completed without the configured image output")
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise ComfyUIProviderTimeout("ComfyUI generation exceeded its overall timeout")
            self._sleep(min(self.poll_interval, remaining))

    def _download_output(self, descriptor, deadline, remaining_bytes):
        if not isinstance(descriptor, dict):
            raise ComfyUIProviderError("ComfyUI returned an invalid image descriptor")
        filename = descriptor.get("filename")
        subfolder = descriptor.get("subfolder", "")
        image_type = descriptor.get("type", "output")
        if not _safe_filename(filename) or not _safe_subfolder(subfolder):
            raise ComfyUIProviderError("ComfyUI returned an unsafe image descriptor")
        if image_type not in ("output", "temp"):
            raise ComfyUIProviderError("ComfyUI returned an unsupported image storage type")
        query = urllib.parse.urlencode({
            "filename": filename, "subfolder": subfolder, "type": image_type,
        })
        content = self._transport.request_bytes(
            "/view?{}".format(query), timeout=self._remaining(deadline),
            limit=min(remaining_bytes, self._transport.max_image_bytes),
        )
        return GeneratedImage(content, _image_mime_type(content))

    def generate_image(self, request):
        if request.reference_images and not self.supports_reference_images:
            raise ComfyUIProviderError("selected ComfyUI workflow does not support reference images")
        if request.reference_images and len(request.reference_images) != len(self.profile.reference_image_bindings):
            raise ComfyUIProviderError("request reference-image count does not match the workflow profile")
        if request.model is not None and request.model not in (self.profile.model_id, self.profile.profile_id):
            raise ComfyUIProviderError("requested model does not match the configured ComfyUI workflow profile")
        if request.negative_prompt is not None and self.profile.negative_prompt is None:
            raise ComfyUIProviderError("configured ComfyUI workflow has no negative-prompt binding")
        if request.width is not None and self.profile.width is None:
            raise ComfyUIProviderError("configured ComfyUI workflow has no width binding")
        if request.height is not None and self.profile.height is None:
            raise ComfyUIProviderError("configured ComfyUI workflow has no height binding")
        if request.count > 1 and self.profile.count is None:
            raise ComfyUIProviderError("configured ComfyUI workflow has no batch-count binding")

        if not self._semaphore.acquire(timeout=self.queue_timeout):
            raise ComfyUIProviderTimeout("ComfyUI generation queue wait timed out")
        started = self._clock()
        deadline = started + self.overall_timeout
        prompt_id = None
        try:
            workflow = thaw_json_value(self.profile.workflow)
            self._set_binding(workflow, self.profile.positive_prompt, request.prompt)
            if self.profile.negative_prompt is not None:
                self._set_binding(workflow, self.profile.negative_prompt, request.negative_prompt or "")
            if request.width is not None:
                self._set_binding(workflow, self.profile.width, request.width)
            if request.height is not None:
                self._set_binding(workflow, self.profile.height, request.height)
            if self.profile.count is not None:
                self._set_binding(workflow, self.profile.count, request.count)
            for reference, binding in zip(request.reference_images, self.profile.reference_image_bindings):
                filename = self._upload_reference(reference, deadline)
                self._set_binding(workflow, binding, filename)

            prompt_id = self._queue(workflow, deadline)
            descriptors = self._wait_for_outputs(prompt_id, deadline)
            if len(descriptors) != request.count:
                raise ComfyUIProviderError(
                    "ComfyUI returned {} images for a request of {}".format(
                        len(descriptors), request.count
                    )
                )
            images = []
            total_bytes = 0
            for descriptor in descriptors:
                image = self._download_output(
                    descriptor, deadline, self.max_response_bytes - total_bytes
                )
                total_bytes += len(image.content)
                if total_bytes > self.max_response_bytes:
                    raise ComfyUIProviderError("ComfyUI image outputs exceeded the configured byte limit")
                images.append(image)
            elapsed_ms = max(0, int((self._clock() - started) * 1000))
            return ImageGenerationResponse(
                images=tuple(images), provider=self.name,
                model=self.profile.model_id,
                usage={"duration_ms": elapsed_ms},
            )
        except ComfyUIProviderTimeout:
            if prompt_id is not None:
                self._interrupt(prompt_id)
            raise
        finally:
            self._semaphore.release()


def register_selected_comfyui_provider(
    ai_service,
    capabilities,
    model_profiles,
    workflow_profiles,
    *,
    default=False,
    **provider_options
):
    """Select a host-validated runtime profile and register its matching workflow.

    Model/profile identity, execution backend, and reference-image capability
    must agree exactly. No provider is registered when selection is ambiguous
    or the hardware has no validated compatible profile.
    """
    if not isinstance(default, bool):
        raise TypeError("default must be a boolean")
    if not isinstance(capabilities, HardwareCapabilities):
        raise TypeError("capabilities must be HardwareCapabilities")
    model_profiles = tuple(model_profiles)
    workflow_profiles = tuple(workflow_profiles)
    if any(not isinstance(item, ImageModelProfile) for item in model_profiles):
        raise TypeError("model_profiles must contain ImageModelProfile instances")
    if any(not isinstance(item, ComfyUIWorkflowProfile) for item in workflow_profiles):
        raise TypeError("workflow_profiles must contain ComfyUIWorkflowProfile instances")
    if len({item.profile_id for item in workflow_profiles}) != len(workflow_profiles):
        raise ValueError("ComfyUI workflow profile IDs must be unique")
    selection = select_model_profile(capabilities, model_profiles)
    if selection.selected_profile_id is None:
        raise ComfyUIProviderError("no benchmark-validated ComfyUI model profile matches the supplied host capabilities")
    model_profile = next(
        item for item in model_profiles if item.profile_id == selection.selected_profile_id
    )
    workflow_profile = next(
        (item for item in workflow_profiles if item.profile_id == selection.selected_profile_id),
        None,
    )
    if workflow_profile is None:
        raise ComfyUIProviderError("selected hardware profile has no configured ComfyUI workflow")
    if workflow_profile.model_id != model_profile.model_id:
        raise ComfyUIProviderError("ComfyUI workflow model does not match the selected model profile")
    if workflow_profile.backend.lower() != model_profile.backend.lower():
        raise ComfyUIProviderError("ComfyUI workflow backend does not match the selected hardware profile")
    if workflow_profile.supports_reference_images != model_profile.supports_reference_images:
        raise ComfyUIProviderError("ComfyUI reference-image capability does not match the selected model profile")
    image_service = getattr(ai_service, "images", None)
    register = getattr(image_service, "register_provider", None)
    if not callable(register):
        raise TypeError("ai_service must expose an image service with register_provider")
    provider = ComfyUIImageProvider(workflow_profile, **provider_options)
    register(provider, default=default)
    return provider


__all__ = [
    "ComfyUIProviderError", "ComfyUIProviderTimeout",
    "WorkflowInputBinding", "ComfyUIWorkflowProfile", "ComfyUIImageProvider",
    "register_selected_comfyui_provider",
]
