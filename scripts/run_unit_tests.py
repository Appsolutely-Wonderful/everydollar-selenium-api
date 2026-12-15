"""Run the repository's credential-free unittest suite."""

from pathlib import Path
import sys
import unittest


def main():
    tests_directory = Path.cwd() / "tests"
    if not tests_directory.is_dir():
        print(
            f"No tests directory found at {tests_directory}; run this command from the repository root.",
            file=sys.stderr,
        )
        return 2

    suite = unittest.defaultTestLoader.discover(
        str(tests_directory), pattern="test*.py"
    )
    if suite.countTestCases() == 0:
        print(
            f"No tests discovered in {tests_directory}; add test*.py files or check test discovery.",
            file=sys.stderr,
        )
        return 2

    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
