import contextlib
import io
import unittest

import idiot


class HelloTests(unittest.TestCase):
    def test_hello_returns_expected_message(self):
        expected = "Hello World!\nWelcome to Purple Idiot."
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            result = idiot.hello()

        self.assertEqual(result, expected)
        self.assertEqual(output.getvalue().strip(), expected)

    def test_package_version_is_available(self):
        self.assertEqual(idiot.__version__, "0.2.0")


if __name__ == "__main__":
    unittest.main()
