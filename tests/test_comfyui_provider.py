import json
import unittest
import urllib.request
from unittest.mock import patch

from idiot.ai import (
    AIService, ImageGenerationReference, ImageGenerationRequest,
    register_selected_comfyui_provider,
)
from idiot.ai.comfyui_provider import (
    ComfyUIImageProvider, ComfyUIProviderError, ComfyUIProviderTimeout,
    ComfyUIWorkflowProfile, WorkflowInputBinding, _NoRedirectHandler,
    _validate_loopback_url,
)
from idiot.ai.image_runtime import AcceleratorInfo, HardwareCapabilities, ImageModelProfile


PNG = b"\x89PNG\r\n\x1a\n" + b"fake-png-data"
JOB_ID = "123e4567-e89b-12d3-a456-426614174000"


class FakeResponse:
    def __init__(self, body, status=200):
        self.body = body
        self.status = status
        self.closed = False

    def getcode(self):
        return self.status

    def read(self, limit=-1):
        return self.body if limit < 0 else self.body[:limit]

    def close(self):
        self.closed = True


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return FakeResponse(response)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, duration):
        self.now += duration


def json_bytes(value):
    return json.dumps(value).encode("utf-8")


def workflow_profile(*, references=False, count_binding=True):
    workflow = {
        "1": {"class_type": "CLIPTextEncode", "inputs": {"text": "original"}},
        "2": {"class_type": "SaveImage", "inputs": {"filename_prefix": "test"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "negative"}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {
            "width": 512, "height": 512, "batch_size": 1,
        }},
    }
    reference_bindings = ()
    if references:
        workflow["5"] = {"class_type": "LoadImage", "inputs": {"image": "reference.png"}}
        reference_bindings = (WorkflowInputBinding("5", "image"),)
    return ComfyUIWorkflowProfile(
        profile_id="quality-v1",
        model_id="test-model",
        workflow=workflow,
        positive_prompt=WorkflowInputBinding("1", "text"),
        negative_prompt=WorkflowInputBinding("3", "text"),
        width=WorkflowInputBinding("4", "width"),
        height=WorkflowInputBinding("4", "height"),
        count=WorkflowInputBinding("4", "batch_size") if count_binding else None,
        output_node_id="2",
        reference_image_bindings=reference_bindings,
        supports_reference_images=references,
    )


def completed_job(count=1):
    return {
        JOB_ID: {
            "status": {"status_str": "success", "completed": True},
            "outputs": {
                "2": {
                    "images": [
                        {"filename": "render-{}.png".format(i), "subfolder": "", "type": "output"}
                        for i in range(count)
                    ]
                }
            },
        }
    }


class ComfyUIProviderTests(unittest.TestCase):
    def provider(self, opener, profile=None, **kwargs):
        return ComfyUIImageProvider(
            profile or workflow_profile(), opener=opener,
            request_timeout=1, overall_timeout=5, poll_interval=0.01,
            sleeper=lambda duration: None, **kwargs
        )

    def test_only_loopback_endpoints_are_accepted(self):
        self.assertEqual(_validate_loopback_url("http://127.0.0.1:8188/"), "http://127.0.0.1:8188")
        self.assertEqual(_validate_loopback_url("http://localhost:8188"), "http://localhost:8188")
        self.assertEqual(_validate_loopback_url("http://[::1]:8188"), "http://[::1]:8188")
        for url in (
            "http://192.168.1.10:8188",
            "https://comfy.example.com",
            "http://user:secret@127.0.0.1:8188",
            "http://127.0.0.1:8188/api",
            "http://127.0.0.1:8188?token=x",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                _validate_loopback_url(url)

    def test_default_transport_disables_environment_proxies(self):
        provider = ComfyUIImageProvider(workflow_profile())
        # urllib omits an empty ProxyHandler from OpenerDirector.handlers.
        # build_opener still detects the supplied handler and suppresses its
        # environment-aware default ProxyHandler, so absence is the expected
        # proof that HTTP_PROXY/HTTPS_PROXY cannot be consulted.
        proxy_handlers = [
            item for item in provider._transport._opener.handlers
            if isinstance(item, urllib.request.ProxyHandler)
        ]
        self.assertEqual(proxy_handlers, [])

    def test_profile_freezes_workflow_and_validates_bindings(self):
        source = {
            "1": {"class_type": "Text", "inputs": {"text": "original"}},
            "2": {"class_type": "SaveImage", "inputs": {}},
        }
        profile = ComfyUIWorkflowProfile(
            profile_id="p", model_id="m", workflow=source,
            positive_prompt=WorkflowInputBinding("1", "text"), output_node_id="2",
        )
        source["1"]["inputs"]["text"] = "mutated"
        self.assertEqual(profile.workflow["1"]["inputs"]["text"], "original")
        with self.assertRaises(TypeError):
            profile.workflow["1"]["inputs"]["text"] = "mutated"
        with self.assertRaises(ValueError):
            ComfyUIWorkflowProfile(
                profile_id="p", model_id="m", workflow=source,
                positive_prompt=WorkflowInputBinding("missing", "text"), output_node_id="2",
            )

    def test_reference_support_requires_an_explicit_reference_binding(self):
        with self.assertRaisesRegex(ValueError, "requires at least one image input binding"):
            ComfyUIWorkflowProfile(
                profile_id="p", model_id="m",
                workflow={"1": {"class_type": "SaveImage", "inputs": {"prompt": ""}}},
                positive_prompt=WorkflowInputBinding("1", "prompt"),
                output_node_id="1", supports_reference_images=True,
            )

    def test_generation_maps_inputs_queues_polls_and_downloads_image(self):
        opener = FakeOpener([
            json_bytes({"prompt_id": JOB_ID}),
            json_bytes(completed_job()),
            PNG,
        ])
        provider = self.provider(opener)
        request = ImageGenerationRequest(
            prompt="A cinematic portrait", negative_prompt="blurry",
            model="test-model", width=640, height=768, count=1,
        )
        response = provider.generate_image(request)
        self.assertEqual(response.provider, "comfyui-quality-v1")
        self.assertEqual(response.model, "test-model")
        self.assertEqual(response.images[0].content, PNG)
        self.assertEqual(response.images[0].mime_type, "image/png")
        queued = json.loads(opener.requests[0][0].data.decode("utf-8"))["prompt"]
        self.assertEqual(queued["1"]["inputs"]["text"], "A cinematic portrait")
        self.assertEqual(queued["3"]["inputs"]["text"], "blurry")
        self.assertEqual(queued["4"]["inputs"]["width"], 640)
        self.assertEqual(queued["4"]["inputs"]["height"], 768)
        self.assertEqual(queued["4"]["inputs"]["batch_size"], 1)
        self.assertTrue(opener.requests[0][0].full_url.endswith("/prompt"))
        self.assertIn("/history/" + JOB_ID, opener.requests[1][0].full_url)
        self.assertIn("/view?", opener.requests[2][0].full_url)

    def test_reference_image_is_uploaded_and_bound_to_configured_load_node(self):
        opener = FakeOpener([
            json_bytes({"name": "uploaded-reference.png", "subfolder": "", "type": "input"}),
            json_bytes({"prompt_id": JOB_ID}),
            json_bytes(completed_job()),
            PNG,
        ])
        profile = workflow_profile(references=True)
        provider = self.provider(opener, profile)
        reference = ImageGenerationReference(PNG, "image/png")
        request = ImageGenerationRequest(prompt="Variation", reference_images=(reference,))
        provider.generate_image(request)
        upload_request = opener.requests[0][0]
        self.assertIn("/upload/image", upload_request.full_url)
        self.assertIn(b'name="image"', upload_request.data)
        self.assertIn(PNG, upload_request.data)
        queued = json.loads(opener.requests[1][0].data.decode("utf-8"))["prompt"]
        self.assertEqual(queued["5"]["inputs"]["image"], "uploaded-reference.png")

    def test_reference_images_are_rejected_when_profile_does_not_support_them(self):
        opener = FakeOpener([])
        provider = self.provider(opener)
        request = ImageGenerationRequest(
            prompt="Variation",
            reference_images=(ImageGenerationReference(PNG, "image/png"),),
        )
        with self.assertRaisesRegex(ComfyUIProviderError, "does not support reference images"):
            provider.generate_image(request)
        self.assertEqual(opener.requests, [])

    def test_reference_count_must_match_configured_bindings(self):
        opener = FakeOpener([])
        provider = self.provider(opener, workflow_profile(references=True))
        request = ImageGenerationRequest(
            prompt="Variation",
            reference_images=(
                ImageGenerationReference(PNG, "image/png"),
                ImageGenerationReference(PNG, "image/png"),
            ),
        )
        with self.assertRaisesRegex(ComfyUIProviderError, "count does not match"):
            provider.generate_image(request)
        self.assertEqual(opener.requests, [])

    def test_unknown_model_and_unbound_batch_count_fail_before_network(self):
        opener = FakeOpener([])
        provider = self.provider(opener, workflow_profile(count_binding=False))
        with self.assertRaisesRegex(ComfyUIProviderError, "does not match"):
            provider.generate_image(ImageGenerationRequest(prompt="x", model="other-model"))
        with self.assertRaisesRegex(ComfyUIProviderError, "no batch-count binding"):
            provider.generate_image(ImageGenerationRequest(prompt="x", count=2))
        self.assertEqual(opener.requests, [])

    def test_non_uuid_prompt_id_is_rejected_before_history_lookup(self):
        opener = FakeOpener([json_bytes({"prompt_id": "../../outside"})])
        provider = self.provider(opener)
        with self.assertRaisesRegex(ComfyUIProviderError, "valid prompt ID"):
            provider.generate_image(ImageGenerationRequest(prompt="x"))
        self.assertEqual(len(opener.requests), 1)

    def test_output_count_must_match_requested_batch(self):
        opener = FakeOpener([
            json_bytes({"prompt_id": JOB_ID}),
            json_bytes(completed_job(count=1)),
        ])
        provider = self.provider(opener)
        with self.assertRaisesRegex(ComfyUIProviderError, "returned 1 images for a request of 2"):
            provider.generate_image(ImageGenerationRequest(prompt="x", count=2))
        self.assertEqual(len(opener.requests), 2)

    def test_execution_failure_is_reported_without_exposing_response_body(self):
        opener = FakeOpener([
            json_bytes({"prompt_id": JOB_ID}),
            json_bytes({JOB_ID: {"status": {"status_str": "error", "completed": True}}}),
        ])
        provider = self.provider(opener)
        with self.assertRaisesRegex(ComfyUIProviderError, "workflow execution failed"):
            provider.generate_image(ImageGenerationRequest(prompt="x"))

    def test_unsafe_output_descriptor_is_rejected(self):
        job = {JOB_ID: {"outputs": {"2": {"images": [
            {"filename": "../secret.png", "subfolder": "", "type": "output"}
        ]}}}}
        opener = FakeOpener([json_bytes({"prompt_id": JOB_ID}), json_bytes(job)])
        provider = self.provider(opener)
        with self.assertRaisesRegex(ComfyUIProviderError, "unsafe image descriptor"):
            provider.generate_image(ImageGenerationRequest(prompt="x"))

    def test_image_response_byte_limit_is_enforced(self):
        opener = FakeOpener([
            json_bytes({"prompt_id": JOB_ID}),
            json_bytes(completed_job()),
            PNG,
        ])
        provider = self.provider(opener, max_response_bytes=8)
        with self.assertRaisesRegex(ComfyUIProviderError, "byte limit"):
            provider.generate_image(ImageGenerationRequest(prompt="x"))

    def test_overall_timeout_interrupts_the_specific_prompt(self):
        clock = FakeClock()
        opener = FakeOpener([
            json_bytes({"prompt_id": JOB_ID}),
            json_bytes({}),
            json_bytes({}),
            json_bytes({}),
        ])
        provider = ComfyUIImageProvider(
            workflow_profile(), opener=opener, request_timeout=1,
            overall_timeout=0.15, poll_interval=0.1, queue_timeout=1,
            clock=clock, sleeper=clock.sleep,
        )
        with self.assertRaises(ComfyUIProviderTimeout):
            provider.generate_image(ImageGenerationRequest(prompt="slow"))
        self.assertTrue(opener.requests[-1][0].full_url.endswith("/interrupt"))
        self.assertEqual(
            json.loads(opener.requests[-1][0].data.decode("utf-8")),
            {"prompt_id": JOB_ID},
        )

    def test_redirects_are_not_followed(self):
        handler = _NoRedirectHandler()
        request = urllib.request.Request("http://127.0.0.1:8188/prompt")
        self.assertIsNone(handler.redirect_request(request, None, 302, "Found", {}, "http://evil.test/"))

    def test_comfyui_provider_can_be_registered_without_hardware_discovery(self):
        ai = AIService()
        provider = self.provider(FakeOpener([]))
        ai.images.register_provider(provider)
        self.assertEqual(ai.images.provider_names, (provider.name,))
        self.assertEqual(ai.images.default_provider, provider.name)

    def test_hardware_selection_registers_matching_comfyui_workflow(self):
        hardware = HardwareCapabilities(
            operating_system="Linux", os_release="test", architecture="x86_64",
            cpu_count=8, system_memory_bytes=16 * 1024 ** 3,
            available_system_memory_bytes=8 * 1024 ** 3,
            free_disk_bytes=100 * 1024 ** 3,
            accelerators=(AcceleratorInfo(
                "GPU", "NVIDIA", "cuda", 12 * 1024 ** 3, 8 * 1024 ** 3
            ),),
            verified_inference_backends=("cuda",),
        )
        model = ImageModelProfile(
            profile_id="quality-v1", display_name="Quality",
            model_id="test-model", backend="cuda",
            minimum_system_memory_bytes=8 * 1024 ** 3,
            minimum_available_system_memory_bytes=4 * 1024 ** 3,
            minimum_free_disk_bytes=20 * 1024 ** 3,
            minimum_total_vram_bytes=8 * 1024 ** 3,
            minimum_free_vram_bytes=6 * 1024 ** 3,
            benchmark_status="validated", auto_select_enabled=True,
        )
        ai = AIService()
        opener = FakeOpener([])
        provider = register_selected_comfyui_provider(
            ai, hardware, [model], [workflow_profile()],
            opener=opener, sleeper=lambda duration: None,
        )
        self.assertEqual(provider.name, "comfyui-quality-v1")
        self.assertEqual(ai.images.provider_names, ("comfyui-quality-v1",))
        self.assertEqual(ai.images.default_provider, "comfyui-quality-v1")

    def test_hardware_selection_rejects_workflow_backend_mismatch(self):
        hardware = HardwareCapabilities(
            operating_system="Linux", os_release="test", architecture="x86_64",
            cpu_count=8, system_memory_bytes=16 * 1024 ** 3,
            available_system_memory_bytes=8 * 1024 ** 3,
            free_disk_bytes=100 * 1024 ** 3,
            accelerators=(AcceleratorInfo("GPU", "NVIDIA", "cuda", 12 * 1024 ** 3, 8 * 1024 ** 3),),
            verified_inference_backends=("cuda",),
        )
        model = ImageModelProfile(
            profile_id="quality-v1", display_name="Quality", model_id="test-model",
            backend="cuda", minimum_system_memory_bytes=8 * 1024 ** 3,
            minimum_free_disk_bytes=20 * 1024 ** 3,
            minimum_total_vram_bytes=8 * 1024 ** 3,
            minimum_free_vram_bytes=6 * 1024 ** 3,
            benchmark_status="validated", auto_select_enabled=True,
        )
        workflow = workflow_profile()
        from dataclasses import replace
        workflow = replace(workflow, backend="rocm")
        ai = AIService()
        with self.assertRaisesRegex(ComfyUIProviderError, "backend does not match"):
            register_selected_comfyui_provider(ai, hardware, [model], [workflow])
        self.assertEqual(ai.images.provider_names, ())

    def test_hardware_selection_fails_closed_without_eligible_profile(self):
        hardware = HardwareCapabilities(
            operating_system="Linux", os_release="test", architecture="x86_64",
            cpu_count=4, system_memory_bytes=4 * 1024 ** 3,
            available_system_memory_bytes=2 * 1024 ** 3,
            free_disk_bytes=5 * 1024 ** 3, accelerators=(),
        )
        model = ImageModelProfile(
            profile_id="quality-v1", display_name="Quality", model_id="test-model",
            backend="cuda", minimum_system_memory_bytes=8 * 1024 ** 3,
            minimum_free_disk_bytes=20 * 1024 ** 3,
            minimum_total_vram_bytes=8 * 1024 ** 3,
            minimum_free_vram_bytes=6 * 1024 ** 3,
            benchmark_status="validated", auto_select_enabled=True,
        )
        ai = AIService()
        with self.assertRaisesRegex(ComfyUIProviderError, "no benchmark-validated"):
            register_selected_comfyui_provider(ai, hardware, [model], [workflow_profile()])
        self.assertEqual(ai.images.provider_names, ())

    def test_malformed_comfyui_json_is_rejected(self):
        opener = FakeOpener([b"not-json"])
        provider = self.provider(opener)
        with self.assertRaisesRegex(ComfyUIProviderError, "malformed JSON"):
            provider.generate_image(ImageGenerationRequest(prompt="x"))


if __name__ == "__main__":
    unittest.main()
