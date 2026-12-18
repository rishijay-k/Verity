"""Read process-local telemetry without contacting the document API."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", required=True, type=int)
    args = parser.parse_args()
    path = Path("data/observability") / f"metrics-{args.pid}.json"
    if not path.is_file():
        parser.error("No snapshot for that PID; send a readiness request first.")
    data = json.loads(path.read_text())
    if data["pid"] != args.pid:
        parser.error("Snapshot PID mismatch")
    print("Process:", data["pid"], "Revision:", data["revision"])
    print("Last observed readiness:", data["last_readiness"])
    print("In flight at snapshot:", data["in_flight"])
    print("Completed requests:", sum(r["count"] for r in data["requests"]))
    print("\nRoute | Method | Status | Count | Mean ms | Max ms")
    for row in data["requests"]:
        print(
            f"{row['route']} | {row['method']} | {row['status_class']} | "
            f"{row['count']} | {row['sum_ms'] / row['count']:.1f} | "
            f"{row['max_ms']:.1f}"
        )
    print("\nRaw snapshot:", path)


if __name__ == "__main__":
    main()
