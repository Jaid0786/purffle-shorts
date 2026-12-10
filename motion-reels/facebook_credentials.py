"""Check or rotate only the dedicated KATARIA VERSE Facebook credential."""

import argparse
from datetime import datetime
from getpass import getpass
import os
import re
import subprocess
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from meta_publish import Account, request

APP_ID = "1530530615582907"
PAGE_ID = "1485980834602389"
REPOSITORY = "Jaid0786/purffle-shorts"
SECRET_NAME = "KV_FACEBOOK_PAGE_ACCESS_TOKEN"
REQUIRED = {"pages_manage_posts", "pages_read_engagement"}
IST = ZoneInfo("Asia/Kolkata")
NOTICE_SECONDS = 14 * 86400


def inspect(account, app_secret, *, now=None, require_long_lived=False):
    if account.platform != "facebook" or account.account_id != PAGE_ID or not app_secret:
        raise RuntimeError("The KATARIA VERSE Page ID and dedicated app secret are required.")
    query = urlencode({"input_token": account.token})
    result = request(f"{account.api}/debug_token?{query}", f"{APP_ID}|{app_secret}").get("data")
    if not isinstance(result, dict) or result.get("is_valid") is not True:
        raise RuntimeError("Meta reports that the Page token is invalid. Renew authorization.")
    if str(result.get("app_id")) != APP_ID or result.get("type") != "PAGE":
        raise RuntimeError("Meta did not confirm a Page token from the dedicated KATARIA VERSE app.")
    scopes = result.get("scopes")
    if not isinstance(scopes, list) or not REQUIRED <= set(scopes):
        raise RuntimeError("The Page token is missing required publishing or read permission.")
    account.verify()
    clock = datetime.now(IST) if now is None else now
    for key, label in (("expires_at", "Token expiry"), ("data_access_expires_at", "Data access expiry")):
        stamp = result.get(key)
        if type(stamp) is not int or stamp < 0:
            raise RuntimeError(f"Meta did not return a verifiable {label.lower()}.")
        if stamp == 0:
            print(f"{label}: no fixed expiration reported.")
            continue
        deadline = datetime.fromtimestamp(stamp, IST)
        remaining = (deadline - clock).total_seconds()
        print(f"{label}: {deadline:%d %b %Y %H:%M IST}")
        if remaining <= 0:
            raise RuntimeError(f"{label} has passed. Renew authorization.")
        if remaining <= NOTICE_SECONDS:
            print(f"::warning::{label} is within 14 days. Renew KATARIA VERSE Facebook authorization.")
    if require_long_lived and result["expires_at"] != 0:
        raise RuntimeError("Meta returned a fixed token expiration. GitHub secret was not changed.")
    return result


def exchange(version, user_token, app_secret):
    if not re.fullmatch(r"v[0-9]{1,2}\.[0-9]", version):
        raise RuntimeError("Invalid Graph API version.")
    if not user_token or not app_secret:
        raise RuntimeError("A fresh user token and the dedicated app secret are required.")
    api = f"https://graph.facebook.com/{version}"
    debug = request(f"{api}/debug_token?{urlencode({'input_token': user_token})}",
                    f"{APP_ID}|{app_secret}").get("data")
    if (not isinstance(debug, dict) or debug.get("is_valid") is not True
            or str(debug.get("app_id")) != APP_ID or debug.get("type") != "USER"):
        raise RuntimeError("Start with a valid User Token from the dedicated KATARIA VERSE app.")
    args = urlencode({"grant_type": "fb_exchange_token", "client_id": APP_ID,
                      "client_secret": app_secret, "fb_exchange_token": user_token})
    longer = request(f"{api}/oauth/access_token?{args}", user_token).get("access_token")
    if not isinstance(longer, str) or not longer:
        raise RuntimeError("Meta did not return a long-lived User token.")
    fields = {"fields": "id,access_token,tasks", "limit": 100}
    for _ in range(10):
        result = request(f"{api}/me/accounts?{urlencode(fields)}", longer)
        for row in result.get("data", []):
            if str(row.get("id")) == PAGE_ID:
                token = row.get("access_token")
                if not isinstance(token, str) or not token or "CREATE_CONTENT" not in row.get("tasks", []):
                    raise RuntimeError("The dedicated Page did not return a publishing credential.")
                return Account("facebook", PAGE_ID, version, token)
        paging = result.get("paging") or {}
        after = (paging.get("cursors") or {}).get("after")
        if not (paging.get("next") and after):
            break
        fields["after"] = after
    raise RuntimeError("The authorized user token did not list the dedicated KATARIA VERSE Page.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["check", "rotate"])
    parser.add_argument("--version", default="v27.0")
    args = parser.parse_args()
    if args.mode == "check":
        inspect(Account.load("facebook", os.environ), os.environ.get("KV_FACEBOOK_APP_SECRET", ""))
    else:
        if not os.isatty(0):
            raise RuntimeError("Run rotation in an interactive terminal for hidden input.")
        if subprocess.run(["gh", "auth", "status", "--hostname", "github.com"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            raise RuntimeError("Sign in to GitHub CLI with authorized access to the dedicated repo.")
        app_secret = getpass("KATARIA VERSE Meta App Secret: ").strip()
        user_token = getpass("Fresh KATARIA VERSE User Token: ").strip()
        account = exchange(args.version, user_token, app_secret)
        inspect(account, app_secret, require_long_lived=True)
        subprocess.run(["gh", "secret", "set", SECRET_NAME, "--repo", REPOSITORY],
                       input=account.token + "\n", text=True, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("Verified long-lived Facebook Page token saved in the dedicated GitHub repository.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError, ValueError) as exc:
        if isinstance(exc, RuntimeError):
            raise SystemExit(str(exc)) from None
        raise SystemExit("Credential check could not complete. No credential values were printed.") from None
