"""Lifecycle tests for the TACTO module foundation."""

import unittest

from idiot import Tacto, create
from idiot.tacto import TactoService


class TactoModuleTests(unittest.TestCase):
    def test_public_module_and_service_exports(self):
        module = Tacto()
        self.assertIsInstance(module.service, TactoService)
        self.assertEqual(module.metadata.name, "tacto")

    def test_tacto_is_opt_in_and_does_not_change_default_builtins(self):
        runtime = create()
        self.assertEqual(runtime.modules.names(), ("ai", "creative", "frs"))
        runtime.stop()

    def test_module_service_binds_and_unbinds_with_runtime(self):
        runtime = create(include_builtins=False)
        module = runtime.register_module(Tacto())

        self.assertIs(runtime.modules.get("tacto"), module)
        self.assertFalse(module.service.initialized)

        runtime.start()
        self.assertTrue(module.service.initialized)
        self.assertIs(module.service.runtime, runtime)

        runtime.stop()
        self.assertFalse(module.service.initialized)
        self.assertIsNone(module.service.runtime)

    def test_service_rejects_none_runtime(self):
        with self.assertRaises(TypeError):
            TactoService().bind_runtime(None)


if __name__ == "__main__":
    unittest.main()
