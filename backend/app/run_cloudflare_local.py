"""Start the loopback-only synthetic Care API with the verified Free selector."""
import argparse
import os
from pathlib import Path

from .windows_credentials import read_token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--confirm-free-no-billing", action="store_true", required=True)
    args = parser.parse_args()
    if not args.database.is_absolute() or not args.database.parent.is_dir():
        parser.error("Database must be an absolute path in an existing private directory")
    read_token()
    os.environ["AUTOMA_CARE_MA_PROVIDER"] = "cloudflare-workers-ai"
    os.environ["AUTOMA_CARE_CLOUDFLARE_FREE_VERIFIED"] = "synthetic-free-v1"
    os.environ["CLOUDFLARE_ACCOUNT_ID"] = args.account_id
    os.environ["AUTOMA_CARE_LOCAL_PROFILES"] = "1"
    os.environ["AUTOMA_CARE_DB_PATH"] = str(args.database)
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, access_log=False)


if __name__ == "__main__":
    main()
