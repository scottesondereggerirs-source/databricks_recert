#!/usr/bin/env python3
"""Renew a Databricks CLI workspace login from a remote terminal."""

import argparse
import configparser
import getpass
import http.client
import os
import shutil
import subprocess
import sys
import warnings
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def workspace_url(value):
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    try:
        url = urlsplit(value)
        if (
            url.scheme == "https"
            and url.hostname
            and not any(character.isspace() for character in value)
            and url.username is None
            and url.path in ("", "/")
            and not url.query
            and not url.fragment
            and url.port in (None, 443)
        ):
            return value.rstrip("/")
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("enter a Databricks workspace hostname or HTTPS base URL")


def select_workspace(host, profile):
    if host:
        return workspace_url(host)

    config_path = Path(os.environ.get("DATABRICKS_CONFIG_FILE") or "~/.databrickscfg").expanduser()
    config = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        config.read(config_path, encoding="utf-8")
    except configparser.Error:
        raise RuntimeError("Could not read the Databricks profile. Pass --host with the workspace URL.") from None
    saved_host = config.get(profile, "host", fallback="").strip()

    if host is None and saved_host:
        return workspace_url(saved_host)

    prompt = f"Workspace URL [{saved_host}]: " if saved_host else "Workspace URL: "
    return workspace_url(input(prompt).strip() or saved_host)


def read_challenge(output):
    for line in output:
        print(line, end="", flush=True)
        if not line.strip().startswith("https://"):
            continue
        query = parse_qs(urlsplit(line.strip()).query)
        if query.get("state") and query.get("redirect_uri"):
            return query["state"][0], query["redirect_uri"][0]
    return None


def callback_target(value, expected, state):
    try:
        url = urlsplit(value)
        if (
            url.scheme != "http"
            or url.hostname not in LOOPBACK_HOSTS
            or url.netloc != expected.netloc
            or (url.path or "/") != (expected.path or "/")
            or url.fragment
            or any(character.isspace() for character in value)
        ):
            raise ValueError
    except ValueError:
        raise ValueError("Paste the full localhost URL from the browser address bar.") from None

    query = parse_qs(url.query)
    if query.get("state") != [state]:
        raise ValueError("That link belongs to a different sign-in. Use the tab opened from the link above.")
    if len(query.get("code", [])) != 1:
        raise ValueError("The callback has no usable authorization code. Check the browser sign-in.")
    return (url.path or "/") + "?" + url.query


def complete_challenge(state, redirect_uri):
    expected = urlsplit(redirect_uri)
    if expected.scheme != "http" or expected.hostname not in LOOPBACK_HOSTS:
        raise RuntimeError("The CLI advertised a callback outside this Workstation's loopback interface.")

    print("\nCopy the HTTPS link above into a new browser tab and sign in.")
    print("If the browser cannot reach localhost, copy the full URL from its address bar.")
    while True:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            value = getpass.getpass("Paste the localhost URL (hidden), or press Enter if the browser says success: ")
        if not value.strip():
            return
        try:
            target = callback_target(value.strip(), expected, state)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            continue
        break

    connection = http.client.HTTPConnection(expected.hostname, expected.port, timeout=10)
    try:
        # Preserve the raw query string and use a direct connection so proxies
        # and redirects never receive the authorization code.
        connection.request("GET", target)
        response = connection.getresponse()
        if response.status >= 400:
            print(f"The local callback returned HTTP {response.status}.", file=sys.stderr)
    except (OSError, http.client.HTTPException):
        print("The local callback did not return a response. Checking the CLI result.", file=sys.stderr)
    finally:
        connection.close()


def login(cli, host, profile):
    command = [
        cli, "auth", "login", "--host", host, "--profile", profile,
        "--timeout", "5m", "--skip-workspace",
    ]
    with subprocess.Popen(
        command,
        env={**os.environ, "BROWSER": "none"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    ) as process:
        try:
            challenge = read_challenge(process.stdout)
            if challenge is None:
                process.wait(timeout=10)
                raise RuntimeError("The CLI exited before it printed an OAuth sign-in link.")
            complete_challenge(*challenge)
            output, _ = process.communicate(timeout=30)
            print(output, end="", flush=True)
            return process.returncode == 0
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host", const="", nargs="?",
        help="workspace URL or hostname (defaults to the selected profile). Pass --host alone to prompt",
    )
    parser.add_argument("--profile", default="course", help="CLI profile to renew (default: course)")
    args = parser.parse_args()
    cli = shutil.which("databricks")
    if not cli or not sys.stdin.isatty():
        parser.exit(1, "Run this script in a Workstation terminal with databricks on PATH.\n")

    try:
        host = select_workspace(args.host, args.profile)
        if not login(cli, host, args.profile):
            parser.exit(1, "Databricks login failed. See the CLI output above.\n")
        result = subprocess.run(
            [cli, "current-user", "me", "--profile", args.profile],
            stdout=subprocess.DEVNULL, timeout=30,
        )
        if result.returncode:
            parser.exit(1, "The CLI saved the login, but the workspace identity check failed.\n")
    except (KeyboardInterrupt, EOFError):
        parser.exit(1, "\nSign-in canceled.\n")
    except getpass.GetPassWarning:
        parser.exit(1, "\nThis terminal cannot hide the pasted callback.\n")
    except subprocess.TimeoutExpired:
        parser.exit(1, "\nThe Databricks CLI did not finish in time.\n")
    except (argparse.ArgumentTypeError, OSError, RuntimeError) as exc:
        parser.exit(1, f"\n{exc}\n")

    print(f"Databricks authentication verified for profile {args.profile!r}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
