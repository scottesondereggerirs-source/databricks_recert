# Databricks CLI sign-in helpers

These Python scripts help you renew and test the Databricks CLI login for the class workspace from a remote Workstation. They use the `course` profile by default and require only Python 3 and the Databricks CLI on your `PATH`. The workflow was tested with Databricks CLI 1.25.0.

## Renew your login

From a Workstation terminal, run:

```sh
python3 reauth.py
```

1. If prompted for a workspace URL, enter the base URL provided by your instructor. The script can reuse a URL already saved for the selected profile.
2. Copy the HTTPS sign-in link printed in the terminal, paste it into a new browser tab, and sign in with your Databricks account.
3. If the browser lands on a localhost page that it cannot reach, copy the **entire URL** from the address bar, including the query string. Paste it into the script's hidden prompt and press Enter. If the browser reports success, press Enter with the prompt empty.
4. Wait for the script to confirm that your workspace identity was verified.

The script tells the CLI to print the sign-in link directly. It checks that the pasted callback belongs to the current sign-in and forwards it on the Workstation. Keep the callback URL private. The Databricks CLI manages the cached OAuth credentials.

For another workspace, pass the base URL with `--host`, or use `--host` alone to enter it interactively. All three scripts accept `--profile` to select a different CLI profile.

```sh
python3 reauth.py --host https://your-workspace.cloud.databricks.com --profile my-workspace
```

## Test the login

```sh
python3 test_auth.py
```

This checks your workspace identity and makes a read-only catalog request. It runs without a SQL warehouse.

To test SQL execution, supply the ID of a warehouse you have permission to use. This runs `SELECT 1` and checks that it returns `1`. The request can start the warehouse and incur compute charges.

```sh
python3 test_auth.py --warehouse-id YOUR_WAREHOUSE_ID
```

## Clear the login and test again

```sh
python3 deauth.py
```

Confirm the Databricks logout prompt. This clears cached OAuth credentials for the chosen profile and keeps the profile's workspace settings. To test the full cycle, run `test_auth.py` to confirm the login is gone, run `reauth.py`, then run `test_auth.py` again.

If you see a callback state mismatch, open the sign-in link from the current run in a fresh tab and copy the callback from that same tab. If authentication passes and the catalog or SQL check fails, check the permissions for the resource that failed.
