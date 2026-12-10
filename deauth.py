#!/usr/bin/env python3
"""Clear a Databricks CLI profile's cached OAuth credentials."""

import argparse
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="course", help="CLI profile to sign out (default: course)")
    args = parser.parse_args()
    if not args.profile.strip():
        parser.error("--profile needs a profile name")

    cli = shutil.which("databricks")
    if cli is None:
        parser.exit(1, "Databricks CLI is missing from PATH. Run this in your Workstation terminal.\n")

    try:
        result = subprocess.run([cli, "auth", "logout", "--profile", args.profile])
    except KeyboardInterrupt:
        return 130
    except OSError as exc:
        parser.exit(1, f"Could not start the Databricks CLI: {exc}\n")

    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
