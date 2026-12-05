import unittest
from unittest.mock import patch
from types import SimpleNamespace

from idiot.ai.image_runtime import (
    AcceleratorInfo, HardwareCapabilities, ImageModelProfile,
    assess_model_profile, detect_hardware, select_model_profile,
    _parse_rocm_smi_json, _parse_intel_xpu_json, _parse_macos_displays_json,
    _parse_windows_video_json, _run_local_probe, _detect_linux_cgroup_limits, _parse_cpu_set,
)


class ImageRuntimeTests(unittest.TestCase):
    def capabilities(self, *, ram=16 * 1024 ** 3, disk=100 * 1024 ** 3,
                     accelerators=(), verified_backends=("cuda",)):
        return HardwareCapabilities(
            operating_system="Windows", os_release="test", architecture="AMD64",
            cpu_count=8, system_memory_bytes=ram, free_disk_bytes=disk,
            available_system_memory_bytes=ram // 2, accelerators=tuple(accelerators),
            verified_inference_backends=verified_backends,
        )

    def profile(self, **kwargs):
        values = dict(
            profile_id="quality", display_name="Quality", model_id="test/model",
            backend="cuda", minimum_system_memory_bytes=8 * 1024 ** 3,
            minimum_free_disk_bytes=20 * 1024 ** 3,
            minimum_total_vram_bytes=8 * 1024 ** 3,
            minimum_free_vram_bytes=6 * 1024 ** 3,
            priority=20, benchmark_status="validated", auto_select_enabled=True,
        )
        values.update(kwargs)
        return ImageModelProfile(**values)

    def test_profile_validation_requires_benchmark_before_auto_selection(self):
        with self.assertRaisesRegex(ValueError, "requires a validated benchmark"):
            self.profile(benchmark_status="pending")

    def test_profile_validation_rejects_invalid_memory_requirements(self):
        with self.assertRaises(ValueError):
            self.profile(minimum_system_memory_bytes=-1)
        with self.assertRaisesRegex(ValueError, "free VRAM cannot exceed"):
            self.profile(minimum_total_vram_bytes=2, minimum_free_vram_bytes=3)

    def test_assessment_accepts_measured_compatible_hardware(self):
        gpu = AcceleratorInfo("Test GPU", "NVIDIA", "cuda", 12 * 1024 ** 3, 8 * 1024 ** 3)
        result = assess_model_profile(self.capabilities(accelerators=[gpu]), self.profile())
        self.assertTrue(result.compatible)
        self.assertTrue(result.eligible_for_auto_selection)
        self.assertEqual(result.reasons, ())

    def test_assessment_rejects_missing_gpu_and_insufficient_resources(self):
        result = assess_model_profile(
            self.capabilities(ram=4 * 1024 ** 3, disk=5 * 1024 ** 3), self.profile()
        )
        self.assertFalse(result.compatible)
        self.assertTrue(any("RAM" in item for item in result.reasons))
        self.assertTrue(any("disk" in item for item in result.reasons))
        self.assertTrue(any("accelerator" in item for item in result.reasons))

    def test_available_system_ram_is_checked_when_profile_requires_it(self):
        profile = self.profile(minimum_available_system_memory_bytes=10 * 1024 ** 3)
        result = assess_model_profile(self.capabilities(), profile)
        self.assertTrue(any("available system RAM" in item for item in result.reasons))
        self.assertFalse(result.eligible_for_auto_selection)

    def test_free_vram_is_checked_separately_from_total_vram(self):
        gpu = AcceleratorInfo("Test GPU", "NVIDIA", "cuda", 12 * 1024 ** 3, 2 * 1024 ** 3)
        result = assess_model_profile(self.capabilities(accelerators=[gpu]), self.profile())
        self.assertTrue(any("free VRAM" in item for item in result.reasons))
        self.assertFalse(result.eligible_for_auto_selection)

    def test_multiple_gpus_are_assessed_individually(self):
        gpus = [
            AcceleratorInfo("GPU with free memory", "NVIDIA", "cuda", 12 * 1024 ** 3, 8 * 1024 ** 3),
            AcceleratorInfo("GPU with total memory", "NVIDIA", "cuda", 24 * 1024 ** 3, 7 * 1024 ** 3),
        ]
        profile = self.profile(minimum_total_vram_bytes=20 * 1024 ** 3,
                               minimum_free_vram_bytes=6 * 1024 ** 3)
        result = assess_model_profile(self.capabilities(accelerators=gpus), profile)
        self.assertTrue(result.eligible_for_auto_selection)

    def test_unbenchmarked_profile_is_never_auto_selected(self):
        candidate = self.profile(benchmark_status="pending", auto_select_enabled=False)
        gpu = AcceleratorInfo("Test GPU", "NVIDIA", "cuda", 12 * 1024 ** 3, 8 * 1024 ** 3)
        result = assess_model_profile(self.capabilities(accelerators=[gpu]), candidate)
        self.assertTrue(result.compatible)
        self.assertFalse(result.eligible_for_auto_selection)
        self.assertTrue(any("benchmark" in item for item in result.reasons))

    def test_selection_chooses_highest_priority_eligible_profile(self):
        gpu = AcceleratorInfo("Test GPU", "NVIDIA", "cuda", 16 * 1024 ** 3, 12 * 1024 ** 3)
        caps = self.capabilities(accelerators=[gpu])
        light = self.profile(
            profile_id="light", priority=10,
            minimum_total_vram_bytes=4 * 1024 ** 3,
            minimum_free_vram_bytes=2 * 1024 ** 3,
        )
        quality = self.profile(profile_id="quality", priority=20)
        self.assertEqual(select_model_profile(caps, [light, quality]).selected_profile_id, "quality")

    def test_selection_returns_none_when_no_profile_is_eligible(self):
        self.assertIsNone(select_model_profile(self.capabilities(), [self.profile()]).selected_profile_id)

    def test_duplicate_profile_ids_are_rejected(self):
        profile = self.profile()
        with self.assertRaisesRegex(ValueError, "unique"):
            select_model_profile(self.capabilities(), [profile, profile])

    def test_cpu_profile_can_be_assessed_without_accelerator(self):
        cpu = self.profile(
            profile_id="cpu", backend="cpu", minimum_total_vram_bytes=None,
            minimum_free_vram_bytes=None, priority=1,
        )
        caps = self.capabilities(verified_backends=("cpu",))
        self.assertTrue(assess_model_profile(caps, cpu).compatible)

    def test_detected_gpu_does_not_prove_inference_backend_availability(self):
        gpu = AcceleratorInfo("Test GPU", "NVIDIA", "cuda", 12 * 1024 ** 3, 8 * 1024 ** 3)
        caps = self.capabilities(accelerators=[gpu], verified_backends=())
        result = assess_model_profile(caps, self.profile())
        self.assertFalse(result.compatible)
        self.assertFalse(result.eligible_for_auto_selection)
        self.assertTrue(any("inference backend has not been verified" in item for item in result.reasons))

    def test_verified_backend_names_are_normalized_and_validated(self):
        caps = self.capabilities(verified_backends=(" CUDA ",))
        self.assertEqual(caps.verified_inference_backends, ("cuda",))
        with self.assertRaisesRegex(ValueError, "unique"):
            self.capabilities(verified_backends=("cuda", "CUDA"))
        with self.assertRaisesRegex(ValueError, "non-empty"):
            self.capabilities(verified_backends=(" ",))

    def test_hardware_report_contains_no_device_identifiers(self):
        caps = self.capabilities(accelerators=[
            AcceleratorInfo("GPU", "NVIDIA", "cuda", 10, 5)
        ])
        report = caps.to_dict()
        self.assertNotIn("serial", str(report).lower())
        self.assertNotIn("uuid", str(report).lower())
        self.assertEqual(report["accelerators"][0]["name"], "GPU")
        self.assertEqual(report["verified_inference_backends"], ["cuda"])

    def test_rocm_parser_reads_explicit_vram_bytes(self):
        payload = '{"card0":{"Card series":"Radeon RX Test","VRAM Total Memory (B)":"17179869184","VRAM Total Used Memory (B)":"4294967296"}}'
        result = _parse_rocm_smi_json(payload)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].vendor, "AMD")
        self.assertEqual(result[0].backend, "rocm")
        self.assertEqual(result[0].total_memory_bytes, 16 * 1024 ** 3)
        self.assertEqual(result[0].free_memory_bytes, 12 * 1024 ** 3)

    def test_rocm_parser_does_not_guess_unknown_memory_fields(self):
        payload = '{"card0":{"Card series":"Radeon Unknown","VRAM Total Memory (B)":"16 GB","VRAM Total Used Memory (B)":"2 GB"}}'
        result = _parse_rocm_smi_json(payload)
        self.assertEqual(result[0].total_memory_bytes, None)
        self.assertEqual(result[0].free_memory_bytes, None)

    def test_intel_xpu_parser_detects_name_without_guessing_memory(self):
        payload = '{"device_list":[{"device_name":"Intel Arc Test","memory_size":"16GB"}]}'
        result = _parse_intel_xpu_json(payload)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].vendor, "Intel")
        self.assertEqual(result[0].backend, "xpu")
        self.assertIsNone(result[0].total_memory_bytes)
        self.assertIsNone(result[0].free_memory_bytes)

    def test_intel_parser_handles_malformed_and_duplicate_payloads(self):
        self.assertEqual(_parse_intel_xpu_json("not json"), ())
        result = _parse_intel_xpu_json(
            '{"devices":[{"device_name":"Intel Arc"},{"device_name":"Intel Arc"}]}'
        )
        self.assertEqual(len(result), 1)

    def test_macos_parser_identifies_apple_and_discrete_gpu_without_vram_guess(self):
        payload = '{"SPDisplaysDataType":[{"sppci_model":"Apple M3","sppci_vendor":"Apple"},{"sppci_model":"Radeon Pro Test","sppci_vendor":"AMD"}]}'
        result = _parse_macos_displays_json(payload)
        self.assertEqual([item.vendor for item in result], ["Apple", "AMD"])
        self.assertTrue(all(item.backend == "metal" for item in result))
        self.assertTrue(all(item.total_memory_bytes is None for item in result))
    def test_windows_parser_detects_vendor_without_trusting_adapter_ram(self):
        payload = '[{"Name":"AMD Radeon Test","AdapterCompatibility":"Advanced Micro Devices, Inc.","AdapterRAM":4294967295},{"Name":"Intel Arc Test","AdapterCompatibility":"Intel Corporation","AdapterRAM":123456789}]'
        result = _parse_windows_video_json(payload)
        self.assertEqual([item.vendor for item in result], ["AMD", "Intel"])
        self.assertTrue(all(item.backend == "windows-gpu" for item in result))
        self.assertTrue(all(item.total_memory_bytes is None for item in result))

    def test_windows_inventory_backend_cannot_be_auto_selected(self):
        gpu = AcceleratorInfo("AMD Radeon Test", "AMD", "windows-gpu")
        profile = self.profile(backend="windows-gpu", minimum_total_vram_bytes=None,
                               minimum_free_vram_bytes=None)
        result = assess_model_profile(self.capabilities(accelerators=[gpu]), profile)
        self.assertFalse(result.compatible)
        self.assertFalse(result.eligible_for_auto_selection)
        self.assertTrue(any("not an executable inference backend" in item for item in result.reasons))

    def test_windows_parser_filters_virtual_and_malformed_entries(self):
        payload = '[{"Name":"Microsoft Basic Display Adapter"},{"Name":"Remote Display Adapter"},{"Name":"NVIDIA GeForce Test","AdapterCompatibility":"NVIDIA"}]'
        result = _parse_windows_video_json(payload)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].vendor, "NVIDIA")
        self.assertEqual(_parse_windows_video_json("bad json"), ())

    def test_vendor_parser_returns_empty_for_unrecognized_payload(self):
        self.assertEqual(_parse_rocm_smi_json('{"unexpected":true}'), ())
        self.assertEqual(_parse_macos_displays_json('{"unexpected":true}'), ())

    def test_local_probe_uses_fixed_no_shell_command_and_timeout(self):
        completed = SimpleNamespace(returncode=0, stdout='{"ok":true}')
        with patch("idiot.ai.image_runtime.shutil.which", return_value="/usr/bin/test-probe"):
            with patch("idiot.ai.image_runtime.subprocess.run", return_value=completed) as run:
                payload, error = _run_local_probe("test-probe", ("--fixed", "value"), timeout=2)
        self.assertEqual(payload, '{"ok":true}')
        self.assertIsNone(error)
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["/usr/bin/test-probe", "--fixed", "value"])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["timeout"], 2)

    def test_local_probe_rejects_oversized_stdout(self):
        completed = SimpleNamespace(returncode=0, stdout="x" * (1024 * 1024 + 1))
        with patch("idiot.ai.image_runtime.shutil.which", return_value="/usr/bin/test-probe"):
            with patch("idiot.ai.image_runtime.subprocess.run", return_value=completed):
                payload, error = _run_local_probe("test-probe", ())
        self.assertIsNone(payload)
        self.assertIn("oversized", error)


    def test_parse_cpu_set_handles_ranges_and_invalid_input(self):
        self.assertEqual(_parse_cpu_set("0-3,6"), 5)
        self.assertEqual(_parse_cpu_set("2"), 1)
        self.assertIsNone(_parse_cpu_set(""))
        self.assertIsNone(_parse_cpu_set("4-2"))
        self.assertIsNone(_parse_cpu_set("bad"))

    def test_cgroup_v2_limits_are_read_from_process_membership(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            proc = os.path.join(root, "proc")
            cg = os.path.join(root, "cg")
            os.makedirs(os.path.join(proc, "self"))
            os.makedirs(os.path.join(cg, "tenant", "worker"))
            with open(os.path.join(proc, "self", "cgroup"), "w") as stream:
                stream.write("0::/tenant/worker\n")
            values = {
                "memory.max": "8589934592",
                "memory.current": "3221225472",
                "cpu.max": "150000 100000",
                "cpuset.cpus.effective": "0-3",
            }
            for name, value in values.items():
                with open(os.path.join(cg, "tenant", "worker", name), "w") as stream:
                    stream.write(value)
            limits, warnings = _detect_linux_cgroup_limits(proc, cg)
        self.assertEqual(limits["memory_bytes"], 8 * 1024 ** 3)
        self.assertEqual(limits["available_memory_bytes"], 5 * 1024 ** 3)
        self.assertEqual(limits["cpu_count"], 2)
        self.assertEqual(warnings, ())

    def test_cgroup_v2_unlimited_or_missing_values_remain_unknown(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            proc = os.path.join(root, "proc")
            cg = os.path.join(root, "cg")
            os.makedirs(os.path.join(proc, "self"))
            os.makedirs(cg)
            with open(os.path.join(proc, "self", "cgroup"), "w") as stream:
                stream.write("0::/\n")
            with open(os.path.join(cg, "memory.max"), "w") as stream:
                stream.write("max")
            with open(os.path.join(cg, "cpu.max"), "w") as stream:
                stream.write("max 100000")
            limits, _ = _detect_linux_cgroup_limits(proc, cg)
        self.assertIsNone(limits["memory_bytes"])
        self.assertIsNone(limits["cpu_count"])

    def test_cgroup_v1_memory_and_cpu_limits_are_detected(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            proc = os.path.join(root, "proc")
            cg = os.path.join(root, "cg")
            os.makedirs(os.path.join(proc, "self"))
            for sub in ("memory", "cpu"):
                os.makedirs(os.path.join(cg, sub, "slice"))
            with open(os.path.join(proc, "self", "cgroup"), "w") as stream:
                stream.write("5:memory:/slice\n4:cpu,cpuacct:/slice\n")
            files = {
                ("memory", "memory.limit_in_bytes"): "4294967296",
                ("memory", "memory.usage_in_bytes"): "1073741824",
                ("cpu", "cpu.cfs_quota_us"): "250000",
                ("cpu", "cpu.cfs_period_us"): "100000",
            }
            for (controller, name), value in files.items():
                with open(os.path.join(cg, controller, "slice", name), "w") as stream:
                    stream.write(value)
            limits, _ = _detect_linux_cgroup_limits(proc, cg)
        self.assertEqual(limits["memory_bytes"], 4 * 1024 ** 3)
        self.assertEqual(limits["available_memory_bytes"], 3 * 1024 ** 3)
        self.assertEqual(limits["cpu_count"], 3)

    def test_detection_returns_local_facts_and_warning_if_gpu_tool_missing(self):
        with patch("idiot.ai.image_runtime.shutil.which", return_value=None):
            with patch("idiot.ai.image_runtime._system_memory_bytes", return_value=8 * 1024 ** 3):
                caps = detect_hardware()
        self.assertEqual(caps.system_memory_bytes, 8 * 1024 ** 3)
        self.assertTrue(any("nvidia-smi" in item for item in caps.warnings))


if __name__ == "__main__":
    unittest.main()