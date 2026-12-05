"""Regression checks for the documented top-level Python API surfaces."""

import subprocess
import sys
import unittest

import idiot
import idiot.ai
import idiot.core
import idiot.creative
import idiot.frs
import idiot.tacto


class PublicApiTests(unittest.TestCase):
    def test_declared_exports_exist_and_are_unique(self):
        for module in (idiot, idiot.core, idiot.ai, idiot.creative, idiot.frs, idiot.tacto):
            with self.subTest(module=module.__name__):
                exports = module.__all__
                self.assertEqual(len(exports), len(set(exports)))
                for name in exports:
                    self.assertTrue(
                        hasattr(module, name),
                        "{} declares missing export {!r}".format(module.__name__, name),
                    )

    def test_creative_import_does_not_load_optional_otio_library(self):
        code = (
            "import sys; "
            "import idiot.creative; "
            "assert 'opentimelineio' not in sys.modules"
        )
        subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
