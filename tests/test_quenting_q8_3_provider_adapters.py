"""Acceptance tests for the Q8.3 multi-provider registry."""
import unittest

from idiot.quenting.instrument import (
    DeterministicInstrumentSimulator,
    InstrumentCapabilities,
    InstrumentIdentity,
)
from idiot.quenting.provider_adapters import (
    QPUDevice,
    QPUProviderInfo,
    QPUProviderRegistry,
)


class FakeProvider:
    def __init__(self, provider_id="example.cloud", device_id="device.alpha"):
        self.info = QPUProviderInfo(
            provider_id=provider_id,
            display_name="Example Cloud",
            adapter_version="1.0.0",
            status="preview",
            package_name="quenting-example-provider",
            documentation_url="https://example.invalid/docs",
        )
        self.device_id = device_id
        self.created = 0
        self.connected = 0

    def get_provider_info(self):
        return self.info

    async def list_devices(self, configuration):
        caps = InstrumentCapabilities(
            instrument_id=self.device_id,
            provider=self.info.provider_id,
            model="fake-qpu",
            operations=("measure",),
        )
        return [QPUDevice(self.info.provider_id, self.device_id, "Fake QPU",
                          "available", caps)]

    def create_instrument_adapter(self, device_id, configuration):
        if device_id != self.device_id:
            raise KeyError(device_id)
        self.created += 1
        parent = self

        class Adapter(DeterministicInstrumentSimulator):
            def __init__(self):
                super().__init__(instrument_id=device_id, model="fake-qpu")
                self._capabilities = InstrumentCapabilities(
                    instrument_id=device_id,
                    provider=parent.info.provider_id,
                    model="fake-qpu",
                    operations=("measure",),
                )

            async def connect(self):
                parent.connected += 1
                await super().connect()

            async def identify(self):
                identity = await super().identify()
                return InstrumentIdentity(
                    instrument_id=identity.instrument_id,
                    manufacturer="Example",
                    model=identity.model,
                )

        return Adapter()


class BadProvider(FakeProvider):
    async def list_devices(self, configuration):
        return ["not-a-device"]


class QPUProviderRegistryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.registry = QPUProviderRegistry()
        self.provider = FakeProvider()
        self.registry.register(self.provider)

    def test_register_and_list_multiple_providers(self):
        second = FakeProvider("ionq", "ionq.simulator")
        self.registry.register(second)
        self.assertEqual(
            [item.provider_id for item in self.registry.list_providers()],
            ["example.cloud", "ionq"],
        )

    def test_duplicate_registration_requires_explicit_replace(self):
        with self.assertRaises(ValueError):
            self.registry.register(FakeProvider())
        replacement = FakeProvider()
        self.assertEqual(self.registry.register(replacement, replace=True), replacement.info)
        self.assertIs(self.registry.get_provider("example.cloud"), replacement)

    def test_unregister_requires_existing_provider(self):
        info = self.registry.unregister("example.cloud")
        self.assertEqual(info.provider_id, "example.cloud")
        with self.assertRaises(KeyError):
            self.registry.get_provider("example.cloud")

    async def test_list_devices_returns_typed_device(self):
        devices = await self.registry.list_devices("example.cloud")
        self.assertEqual(len(devices), 1)
        self.assertIsInstance(devices[0], QPUDevice)

    async def test_list_devices_passes_configuration_copy(self):
        config = {"region": "test-region"}
        await self.registry.list_devices("example.cloud", config)
        self.assertEqual(config, {"region": "test-region"})

    async def test_rejects_invalid_device_collection(self):
        self.registry.register(BadProvider(), replace=True)
        with self.assertRaises(TypeError):
            await self.registry.list_devices("example.cloud")

    async def test_rejects_duplicate_device_ids(self):
        class Duplicate(FakeProvider):
            async def list_devices(self, configuration):
                item = (await super().list_devices(configuration))[0]
                return [item, item]
        self.registry.register(Duplicate(), replace=True)
        with self.assertRaises(ValueError):
            await self.registry.list_devices("example.cloud")

    async def test_rejects_cross_provider_device(self):
        class CrossProvider(FakeProvider):
            async def list_devices(self, configuration):
                item = (await super().list_devices(configuration))[0]
                return [QPUDevice("other.provider", item.device_id,
                                  item.display_name, item.status,
                                  InstrumentCapabilities(
                                      item.device_id, "other.provider", "fake-qpu",
                                      ("measure",)))]
        self.registry.register(CrossProvider(), replace=True)
        with self.assertRaises(ValueError):
            await self.registry.list_devices("example.cloud")

    def test_create_runner_for_explicit_selection_without_connecting(self):
        runner = self.registry.create_runner(
            "example.cloud", "device.alpha", {"region": "test"}
        )
        self.assertFalse(runner.connected)
        self.assertEqual(self.provider.created, 1)
        self.assertEqual(self.provider.connected, 0)

    def test_unknown_provider_fails_closed(self):
        with self.assertRaises(KeyError):
            self.registry.create_runner("unknown.provider", "device.alpha")

    def test_invalid_identifiers_are_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.create_runner("Example Cloud", "device.alpha")

    def test_adapter_provider_mismatch_fails_closed(self):
        class Mismatch(FakeProvider):
            def create_instrument_adapter(self, device_id, configuration):
                adapter = DeterministicInstrumentSimulator(
                    instrument_id=device_id, model="fake-qpu"
                )
                adapter._capabilities = InstrumentCapabilities(
                    device_id, "different.provider", "fake-qpu", ("measure",)
                )
                return adapter
        self.registry.register(Mismatch(), replace=True)
        with self.assertRaises(ValueError):
            self.registry.create_runner("example.cloud", "device.alpha")

    def test_adapter_device_mismatch_fails_closed(self):
        class Mismatch(FakeProvider):
            def create_instrument_adapter(self, device_id, configuration):
                adapter = DeterministicInstrumentSimulator(
                    instrument_id="wrong.device", model="fake-qpu"
                )
                adapter._capabilities = InstrumentCapabilities(
                    "wrong.device", "example.cloud", "fake-qpu", ("measure",)
                )
                return adapter
        self.registry.register(Mismatch(), replace=True)
        with self.assertRaises(ValueError):
            self.registry.create_runner("example.cloud", "device.alpha")

    async def test_device_ids_preserve_provider_native_identifiers(self):
        class NativeIdProvider(FakeProvider):
            def __init__(self):
                super().__init__("aws.braket", "arn:aws:braket:us-east-1::device/qpu/ionq/Aria-1")
        registry = QPUProviderRegistry()
        registry.register(NativeIdProvider())
        devices = await registry.list_devices("aws.braket")
        self.assertEqual(devices[0].device_id, "arn:aws:braket:us-east-1::device/qpu/ionq/Aria-1")

    def test_provider_info_rejects_non_https_documentation(self):
        with self.assertRaises(ValueError):
            QPUProviderInfo("bad.provider", "Bad", "1.0", documentation_url="http://bad")

    def test_configuration_rejects_non_json_values(self):
        with self.assertRaises(ValueError):
            self.registry.create_runner("example.cloud", "device.alpha", {"bad": object()})

    def test_device_rejects_mismatched_capability_identity(self):
        with self.assertRaises(ValueError):
            QPUDevice(
                "example.cloud", "device.alpha", "Fake", "available",
                InstrumentCapabilities("wrong.device", "example.cloud", "fake-qpu",
                                       ("measure",)),
            )


if __name__ == "__main__":
    unittest.main()
