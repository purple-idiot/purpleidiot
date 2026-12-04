import unittest
from unittest.mock import patch

from idiot.ai.image_runtime import (
    AcceleratorInfo, HardwareCapabilities, ImageModelProfile,
    assess_model_profile, detect_hardware, select_model_profile,
)


class ImageRuntimeTests(unittest.TestCase):
    def capabilities(self, *, ram=16 * 1024 ** 3, disk=100 * 1024 ** 3, accelerators=()):
        return HardwareCapabilities(
            operating_system="Windows", os_release="test", architecture="AMD64",
            cpu_count=8, system_memory_bytes=ram, free_disk_bytes=disk,
            available_system_memory_bytes=ram // 2, accelerators=tuple(accelerators),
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
        self.assertTrue(assess_model_profile(self.capabilities(), cpu).compatible)

    def test_hardware_report_contains_no_device_identifiers(self):
        caps = self.capabilities(accelerators=[
            AcceleratorInfo("GPU", "NVIDIA", "cuda", 10, 5)
        ])
        report = caps.to_dict()
        self.assertNotIn("serial", str(report).lower())
        self.assertNotIn("uuid", str(report).lower())
        self.assertEqual(report["accelerators"][0]["name"], "GPU")

    def test_detection_returns_local_facts_and_warning_if_gpu_tool_missing(self):
        with patch("idiot.ai.image_runtime.shutil.which", return_value=None):
            with patch("idiot.ai.image_runtime._system_memory_bytes", return_value=8 * 1024 ** 3):
                caps = detect_hardware()
        self.assertEqual(caps.system_memory_bytes, 8 * 1024 ** 3)
        self.assertTrue(any("nvidia-smi" in item for item in caps.warnings))


if __name__ == "__main__":
    unittest.main()
