"""Open EveryDollar in a visible browser, then print and save control metadata."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from selenium import webdriver

OUTPUT_DIRECTORY = Path(__file__).resolve().parents[1] / "artifacts" / "inspect-site"
LOGIN_URL = "https://www.everydollar.com/app/sign-in"


def _create_driver(browser, browser_binary=None):
    """Create a visible Selenium browser without relying on the API client."""
    if browser == "firefox":
        options = webdriver.FirefoxOptions()
        driver_class = webdriver.Firefox
    else:
        options = webdriver.ChromeOptions()
        driver_class = webdriver.Chrome
    if browser_binary:
        options.binary_location = browser_binary
    return driver_class(options=options)


_CONTROL_SCRIPT = """
const includeText = arguments[0];
const visible = (element) => {
  const style = window.getComputedStyle(element);
  return element.getClientRects().length > 0
    && style.display !== "none"
    && style.visibility !== "hidden"
    && element.getAttribute("aria-hidden") !== "true";
};
// shortcut: inspect the main document only; traverse frames/shadow roots if the site moves controls there.
return Array.from(document.querySelectorAll(
  "a, input, button, select, textarea, [role='tab']"
)).filter((element) => visible(element)
  && !(element.tagName === "INPUT" && element.type.toLowerCase() === "hidden")
).map((element) => {
  const control = {
    tag: element.tagName,
    id: element.id || "",
    name: element.getAttribute("name") || "",
    type: element.getAttribute("type") || "",
    testId: element.getAttribute("data-testid") || "",
    role: element.getAttribute("role") || "",
    ariaSelected: element.getAttribute("aria-selected"),
    ariaControls: element.getAttribute("aria-controls"),
    ariaExpanded: element.getAttribute("aria-expanded"),
    disabled: Boolean(element.disabled),
    autocomplete: element.getAttribute("autocomplete") || ""
  };
  if (includeText && ["A", "BUTTON"].includes(element.tagName)) {
    control.text = (element.innerText || "").trim();
    control.ariaLabel = element.getAttribute("aria-label") || "";
  }
  return control;
});
"""

_UUID = re.compile(
    r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
)
_URN = re.compile(r"(?i)(urn:[^:]+:)[^\s]+")


def _redact_identifier(value):
    """Redact UUIDs and URN payloads in DOM identifiers before printing."""
    if not isinstance(value, str):
        return value
    value = _UUID.sub("<UUID>", value)
    return _URN.sub(r"\1<REDACTED>", value)


def _sanitize_controls(controls):
    for control in controls:
        for key in ("id", "testId"):
            control[key] = _redact_identifier(control.get(key, ""))
    return controls


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Inspect visible EveryDollar controls and save JSON in artifacts/inspect-site/."
    )
    parser.add_argument(
        "--browser", choices=("firefox", "chromium"), default="firefox",
        help="browser to open (default: firefox)",
    )
    parser.add_argument("--browser-binary", help="browser executable path")
    parser.add_argument(
        "--driver-dir", type=Path,
        help="directory containing an installed compatible WebDriver executable",
    )
    parser.add_argument(
        "--include-text", action="store_true",
        help="include visible link/button text and aria labels in output",
    )
    return parser.parse_args(argv)


def main(argv=None, *, driver_factory=None, input_fn=None, stdout=None, stderr=None):
    args = _parse_args(argv)
    driver_factory = driver_factory or _create_driver
    input_fn = input_fn or input
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    if args.driver_dir:
        os.environ["PATH"] = str(args.driver_dir) + os.pathsep + os.environ.get("PATH", "")

    driver = None
    try:
        driver = driver_factory(args.browser, args.browser_binary)
        driver.get(LOGIN_URL)
        print(
            "Navigate in the browser, then press Enter to print and save visible controls "
            "(q to quit). Sign in manually if needed.",
            file=stdout,
            flush=True,
        )
        while True:
            try:
                command = input_fn("Inspect page (Enter to capture, q to quit): ")
            except EOFError:
                break
            if command.strip().lower() == "q":
                break
            controls = driver.execute_script(_CONTROL_SCRIPT, args.include_text)
            capture_json = json.dumps(_sanitize_controls(controls), indent=2)
            try:
                OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
                timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
                with NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=OUTPUT_DIRECTORY,
                    prefix="controls-" + timestamp + "-", suffix=".json", delete=False,
                ) as capture:
                    capture.write(capture_json + "\n")
                    capture_path = Path(capture.name)
            except OSError as exc:
                print(
                    f"Could not save capture ({type(exc).__name__}). "
                    f"Check write access to {OUTPUT_DIRECTORY}.", file=stderr,
                )
                return 1
            print(capture_json, file=stdout, flush=True)
            print(f"Saved capture: {capture_path}", file=stdout, flush=True)
    except KeyboardInterrupt:
        print("Inspection stopped.", file=stdout)
    except Exception as exc:
        # Avoid logging exception details that might include page URLs or data.
        print(
            f"Could not inspect the page ({type(exc).__name__}). Check that the "
            "browser is installed and a compatible driver is available on PATH.",
            file=stderr,
        )
        return 1
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                print("Could not close the inspection browser cleanly.", file=stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
