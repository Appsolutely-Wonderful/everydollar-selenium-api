"""Start Selenium and verify a local page without contacting EveryDollar."""

import argparse
import subprocess
import sys
from urllib.parse import quote

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from everydollar_api import EveryDollarAPI


def main(argv=None, *, stdout=None, stderr=None):
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=("firefox", "chromium"), default="firefox")
    parser.add_argument("--headed", action="store_true", help="Show the browser window")
    args = parser.parse_args(argv)

    api = None
    failure = None
    success = None
    try:
        api = EveryDollarAPI(headless=not args.headed, browser=args.browser)
        driver = api.driver
        page = quote(
            "<!doctype html><title>EveryDollar browser smoke</title>"
            "<main id='smoke-ready'>Browser and driver are working.</main>"
        )
        driver.get("data:text/html;charset=utf-8," + page)
        WebDriverWait(driver, 10).until(EC.title_is("EveryDollar browser smoke"))
        text = driver.find_element(By.ID, "smoke-ready").text
        if text != "Browser and driver are working.":
            raise RuntimeError("The local smoke page did not return its expected text")

        capabilities = driver.capabilities
        browser_version = capabilities.get("browserVersion", "unknown")
        driver_path = driver.service.path
        result = subprocess.run(
            [driver_path, "--version"], capture_output=True, text=True,
            check=True, timeout=10,
        )
        driver_version = (result.stdout or result.stderr).strip()
        success = (browser_version, driver_version, driver_path)
    except Exception as exc:
        failure = exc
        print(
            f"Browser smoke failed ({type(exc).__name__}): {exc}\n"
            "Check that the selected browser is installed and that Selenium "
            "Manager can reach its driver download service when no cached "
            "compatible driver is available.",
            file=stderr,
        )
    finally:
        if api is not None and api.driver is not None:
            try:
                api.driver.quit()
            except Exception as exc:
                if failure is None:
                    print(
                        f"Browser smoke could not quit the browser cleanly "
                        f"({type(exc).__name__}): {exc}",
                        file=stderr,
                    )
                    failure = exc
                else:
                    print(
                        f"Browser cleanup also failed ({type(exc).__name__}): {exc}",
                        file=stderr,
                    )
            finally:
                api.driver = None
    if failure is None:
        browser_version, driver_version, driver_path = success
        print(f"Browser smoke passed: {args.browser} {browser_version}", file=stdout)
        print(f"Driver: {driver_version}", file=stdout)
        print(f"Driver path: {driver_path}", file=stdout)
    return 1 if failure is not None else 0


if __name__ == "__main__":
    raise SystemExit(main())
