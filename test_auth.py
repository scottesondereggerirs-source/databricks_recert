#!/usr/bin/env python3
"""Check Databricks CLI authentication and workspace access."""

import argparse
import json
import shutil
import subprocess
import sys


def run_cli(label, command, *, timeout=30, read_output=False):
    try:
        return subprocess.run(
            command,
            check=True,
            stdout=subprocess.PIPE if read_output else subprocess.DEVNULL,
            text=True,
            timeout=timeout,
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"{label} failed (Databricks CLI exit code {exc.returncode}).") from None
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{label} timed out after {timeout} seconds.") from None


def check_sql(cli, options, warehouse_id):
    payload = json.dumps({
        "warehouse_id": warehouse_id,
        "statement": "SELECT 1",
        "wait_timeout": "50s",
        "on_wait_timeout": "CANCEL",
    })
    response = run_cli(
        "SQL check",
        [cli, "api", "post", "/api/2.0/sql/statements", "--json", payload, *options],
        timeout=65,
        read_output=True,
    )
    try:
        result = json.loads(response)
        status = result["status"]["state"]
    except (ValueError, KeyError, TypeError):
        raise RuntimeError("The SQL API returned an unexpected response.") from None
    if status != "SUCCEEDED":
        raise RuntimeError(f"SELECT 1 ended with status {status}.")
    if (result.get("result") or {}).get("data_array") != [["1"]]:
        raise RuntimeError("SELECT 1 completed but did not return the expected value.")
    print("SQL check passed. SELECT 1 returned 1.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="course", help="CLI profile to check (default: course)")
    parser.add_argument("--warehouse-id", help="run SELECT 1 on this SQL warehouse instead of listing catalogs")
    args = parser.parse_args()
    if not args.profile.strip():
        parser.error("--profile needs a profile name")

    cli = shutil.which("databricks")
    if cli is None:
        parser.exit(1, "Databricks CLI is missing from PATH. Run this in your Workstation terminal.\n")

    options = ["--profile", args.profile, "--output", "json"]
    try:
        run_cli("Authentication check", [cli, "current-user", "me", *options])
        print(f"Authentication passed for profile {args.profile!r}.", flush=True)
        if args.warehouse_id:
            check_sql(cli, options, args.warehouse_id)
        else:
            run_cli("Catalog check", [cli, "catalogs", "list", "--limit", "1", *options])
            print("Catalog check passed.")
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    except KeyboardInterrupt:
        return 130

    return 0


if __name__ == "__main__":
    sys.exit(main())
