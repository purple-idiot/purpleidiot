import sys
import unittest
from unittest.mock import patch

from idiot.quenting.qpdk_adapter import QPDKAdapter


class QPDKAdapterTests(unittest.TestCase):
    def test_optional_dependency_fails_with_actionable_message(self):
        with patch.dict(sys.modules, {"qpdk": None, "gdsfactory": None}):
            with self.assertRaisesRegex(RuntimeError, "quantum-layout"):
                QPDKAdapter()


if __name__ == "__main__":
    unittest.main()
