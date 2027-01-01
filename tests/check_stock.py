"""Run the offline SethiStock checks with compact output. Pass a Chromium path."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chromium", type=Path)
    args = parser.parse_args()
    if not args.chromium.is_file():
        parser.error("Supply the path to the installed Chromium executable")
    chrome = str(args.chromium.resolve())
    checks = [
        ("calculations", ["node", "tests/stock-studio.cjs"]),
        ("company drivers", ["node", "tests/test-sethistock-company-drivers.cjs"]),
        ("layout, colours and journeys", [sys.executable, "tests/test_stock_studio.py", chrome]),
        ("data freshness and recovery", [sys.executable, "tests/test_stock_v3.py", chrome]),
    ]
    failed = []
    for label, command in checks:
        try:
            run = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 timeout=120, text=True, errors="replace")
            if not run.returncode:
                continue
            message = run.stdout or f"Exit code {run.returncode}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            message = str(exc)
            if isinstance(exc, subprocess.TimeoutExpired) and exc.stdout:
                message += "\n" + exc.stdout.decode(errors="replace")
        failed.append(label)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="stock-check-",
                                         suffix=".log", delete=False) as log:
            log.write(message)
        print(f"FAIL {label} • full log {log.name}", file=sys.stderr)
        print("\n".join(message.splitlines()[-10:])[-1400:], file=sys.stderr)
    print(f"{len(checks) - len(failed)}/{len(checks)} offline SethiStock checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
