from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


RUNNER_PATH = Path(__file__).resolve().parents[1] / "scripts" / "run_unit_tests.py"


class UnitTestRunnerTests(unittest.TestCase):
    def _run_fixture(self, test_files):
        with TemporaryDirectory(prefix="unit test runner ") as temporary_directory:
            root = Path(temporary_directory)
            tests_directory = root / "tests"
            tests_directory.mkdir()
            for filename, contents in test_files.items():
                (tests_directory / filename).write_text(contents, encoding="utf-8")

            return subprocess.run(
                [sys.executable, "-W", "error", str(RUNNER_PATH)],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )

    def test_passing_fixture_reports_test_count(self):
        result = self._run_fixture({
            "test_passing.py": (
                "import unittest\n"
                "class PassingTest(unittest.TestCase):\n"
                "    def test_passes(self):\n"
                "        self.assertTrue(True)\n"
            ),
        })

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Ran 1 test", result.stderr)
        self.assertIn("OK", result.stderr)

    def test_failing_fixture_returns_nonzero(self):
        result = self._run_fixture({
            "test_failing.py": (
                "import unittest\n"
                "class FailingTest(unittest.TestCase):\n"
                "    def test_fails(self):\n"
                "        self.fail('fixture failure')\n"
            ),
        })

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fixture failure", result.stderr)
        self.assertIn("Ran 1 test", result.stderr)

    def test_empty_tests_directory_returns_nonzero_with_guidance(self):
        result = self._run_fixture({})

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No tests discovered", result.stderr)
        self.assertIn("test*.py", result.stderr)

    def test_discovery_import_error_returns_nonzero(self):
        result = self._run_fixture({
            "test_import_error.py": "raise RuntimeError('fixture import failure')\n",
        })

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fixture import failure", result.stderr)


if __name__ == "__main__":
    unittest.main()
