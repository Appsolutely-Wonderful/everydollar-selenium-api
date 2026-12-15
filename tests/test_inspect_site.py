import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import inspect_site

DEFAULT_OUTPUT_DIRECTORY = inspect_site.OUTPUT_DIRECTORY


class FakeDriver:
    def __init__(self, controls=None, fail=False):
        self.controls = controls or []
        self.fail = fail
        self.visited = []
        self.scripts = []
        self.quit_called = False

    def get(self, url):
        self.visited.append(url)

    def execute_script(self, script, include_text):
        self.scripts.append((script, include_text))
        if self.fail:
            raise RuntimeError("inspection failed")
        return [dict(control) for control in self.controls]

    def quit(self):
        self.quit_called = True


class InspectSiteTests(unittest.TestCase):
    def setUp(self):
        self._temporary_directory = TemporaryDirectory(prefix="inspect site tests ")
        self.addCleanup(self._temporary_directory.cleanup)
        self.output_directory = Path(self._temporary_directory.name) / "captures"
        self._output_directory_patch = patch.object(
            inspect_site, "OUTPUT_DIRECTORY", self.output_directory
        )
        self._output_directory_patch.start()
        self.addCleanup(self._output_directory_patch.stop)

    @staticmethod
    def _printed_captures(output):
        decoder = json.JSONDecoder()
        captures = []
        cursor = 0
        while True:
            start = output.find("[", cursor)
            if start < 0:
                return captures
            capture, cursor = decoder.raw_decode(output, start)
            captures.append(capture)

    def test_defaults_to_headed_firefox_and_quits_on_q(self):
        driver = FakeDriver()
        with patch.object(inspect_site.webdriver, "Firefox", return_value=driver) as firefox, \
                patch.object(inspect_site.webdriver, "Chrome") as chrome:
            result = inspect_site.main(
                [], input_fn=lambda _: "q", stdout=io.StringIO(), stderr=io.StringIO(),
            )

        self.assertEqual(result, 0)
        firefox.assert_called_once()
        self.assertIsInstance(firefox.call_args.kwargs["options"], inspect_site.webdriver.FirefoxOptions)
        self.assertNotIn("-headless", firefox.call_args.kwargs["options"].arguments)
        chrome.assert_not_called()
        self.assertEqual(driver.visited, [inspect_site.LOGIN_URL])
        self.assertTrue(driver.quit_called)
        self.assertFalse(self.output_directory.exists())

    def test_default_output_directory_is_repository_relative(self):
        expected = (
            Path(inspect_site.__file__).resolve().parents[1]
            / "artifacts"
            / "inspect-site"
        )
        self.assertEqual(DEFAULT_OUTPUT_DIRECTORY, expected)

    def test_chromium_and_include_text_print_scrubbed_controls(self):
        driver = FakeDriver([{
            "tag": "BUTTON", "id": "tab-123e4567-e89b-12d3-a456-426614174000",
            "testId": "BudgetItem_label-urn:everydollar:budget:abc123",
            "text": "Groceries $65.00", "ariaLabel": "Groceries",
        }])
        output = io.StringIO()
        commands = iter(("", "", "q"))
        browser_binary = str(Path("browser installation") / "browser")

        with patch.object(inspect_site.webdriver, "Chrome", return_value=driver) as chrome, \
                patch.object(inspect_site.webdriver, "Firefox") as firefox:
            result = inspect_site.main(
                ["--browser", "chromium", "--browser-binary", browser_binary, "--include-text"],
                input_fn=lambda _: next(commands), stdout=output, stderr=io.StringIO(),
            )

        self.assertEqual(result, 0)
        chrome.assert_called_once()
        options = chrome.call_args.kwargs["options"]
        self.assertIsInstance(options, inspect_site.webdriver.ChromeOptions)
        self.assertEqual(options.binary_location, browser_binary)
        self.assertNotIn("--headless", options.arguments)
        firefox.assert_not_called()
        self.assertTrue(driver.scripts[0][1])
        self.assertIn("<UUID>", output.getvalue())
        self.assertIn("urn:everydollar:<REDACTED>", output.getvalue())
        self.assertIn("Groceries $65.00", output.getvalue())
        self.assertTrue(driver.quit_called)

        captures = sorted(self.output_directory.glob("controls-*.json"))
        self.assertEqual(len(captures), 2)
        self.assertNotEqual(captures[0].name, captures[1].name)
        self.assertTrue(all(
            not any(char in path.name for char in '<>:"/\\|?*')
            for path in captures
        ))
        printed_captures = self._printed_captures(output.getvalue())
        self.assertEqual(len(printed_captures), 2)
        self.assertEqual(
            [json.loads(path.read_text(encoding="utf-8")) for path in captures],
            printed_captures,
        )
        for path, printed_capture in zip(captures, printed_captures):
            self.assertTrue(path.is_absolute())
            self.assertEqual(path.read_text(encoding="utf-8"),
                             json.dumps(printed_capture, indent=2) + "\n")
            self.assertIn(f"Saved capture: {path}", output.getvalue())
        serialized = captures[0].read_text(encoding="utf-8")
        self.assertIn('"id": "tab-<UUID>"', serialized)
        self.assertIn('"testId": "BudgetItem_label-urn:everydollar:<REDACTED>"', serialized)

    def test_text_is_omitted_by_default_and_failure_still_quits(self):
        driver = FakeDriver(fail=True)
        errors = io.StringIO()
        result = inspect_site.main(
            ["--browser", "chromium"],
            driver_factory=lambda *_: driver,
            input_fn=lambda _: "",
            stdout=io.StringIO(),
            stderr=errors,
        )
        self.assertEqual(result, 1)
        self.assertFalse(driver.scripts[0][1])
        self.assertIn("RuntimeError", errors.getvalue())
        self.assertTrue(driver.quit_called)
        self.assertFalse(self.output_directory.exists())

    def test_capture_write_failure_reports_action_and_still_quits(self):
        driver = FakeDriver([{"tag": "BUTTON", "id": "save-me"}])
        errors = io.StringIO()
        # A regular file at the configured directory path makes mkdir fail
        # without depending on platform-specific permission semantics.
        self.output_directory.write_text("not a directory", encoding="utf-8")

        result = inspect_site.main(
            ["--browser", "chromium"],
            driver_factory=lambda *_: driver,
            input_fn=lambda _: "",
            stdout=io.StringIO(),
            stderr=errors,
        )

        self.assertEqual(result, 1)
        self.assertIn("Could not save capture", errors.getvalue())
        self.assertIn(str(self.output_directory), errors.getvalue())
        self.assertTrue(driver.quit_called)

    def test_driver_directory_is_prepended_only_for_this_process(self):
        with TemporaryDirectory(prefix="browser drivers ") as driver_directory:
            existing_path = str(Path("existing tools"))
            for separator in (":", ";"):
                with self.subTest(separator=separator), patch.dict(
                    os.environ, {"PATH": existing_path}
                ), patch("scripts.inspect_site.os.pathsep", separator):
                    result = inspect_site.main(
                        ["--driver-dir", driver_directory],
                        driver_factory=lambda *_: FakeDriver(),
                        input_fn=lambda _: "q",
                        stdout=io.StringIO(),
                        stderr=io.StringIO(),
                    )
                    self.assertEqual(result, 0)
                    self.assertEqual(
                        os.environ["PATH"], driver_directory + separator + existing_path
                    )

    def test_windows_browser_path_is_forwarded_without_shell_escaping(self):
        browser_binary = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        driver = FakeDriver()
        with patch.object(inspect_site.webdriver, "Chrome", return_value=driver) as chrome:
            result = inspect_site.main(
                ["--browser", "chromium", "--browser-binary", browser_binary],
                input_fn=lambda _: "q", stdout=io.StringIO(), stderr=io.StringIO(),
            )

        self.assertEqual(result, 0)
        self.assertEqual(
            chrome.call_args.kwargs["options"].binary_location, browser_binary
        )
        self.assertEqual(driver.visited, [inspect_site.LOGIN_URL])


if __name__ == "__main__":
    unittest.main()
