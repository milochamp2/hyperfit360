"""Prove an Atlas connection string works before Render depends on it.

A bad string fails on Render as a timeout during startup, which reads like a
dozen unrelated problems. Ten seconds here saves that.

    1. put the string in backend/.env as ATLAS_TEST_URL
    2. python check_atlas.py
    3. delete the line again

Reads ATLAS_TEST_URL, never MONGO_URL, so running it cannot touch the
database this machine develops against. Nothing is written, and the string is
never printed - only its host, so a wrong cluster is still obvious.
"""
import asyncio
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv(Path(__file__).parent / ".env")

URL = os.environ.get("ATLAS_TEST_URL")

# A custom password often contains characters that are structural in a URL - @
# splits host from credentials, / ends the authority, # starts a fragment - so a
# working password can still produce a broken string. Supplying it separately as
# ATLAS_PASSWORD lets us percent-encode it correctly instead.
PASSWORD = os.environ.get("ATLAS_PASSWORD")
if URL and PASSWORD:
    from urllib.parse import quote
    encoded = quote(PASSWORD, safe="")
    head, _, tail = URL.partition("://")
    creds, _, host = tail.partition("@")
    user = creds.split(":", 1)[0]
    URL = f"{head}://{user}:{encoded}@{host}"
    if encoded != PASSWORD:
        print("note: the password contained characters that had to be "
              "percent-encoded for the URL")


def redact(url: str) -> str:
    """Host and user only - enough to spot the wrong cluster, no password."""
    m = re.match(r"(mongodb(?:\+srv)?://)([^:]+):[^@]+@(.+?)(?:/|\?|$)", url)
    if not m:
        return "(unrecognised connection string format)"
    return f"{m.group(1)}{m.group(2)}:****@{m.group(3)}"


async def main():
    if not URL:
        sys.exit("ATLAS_TEST_URL is not set in backend/.env - add it, then re-run.")

    print(f"connecting to {redact(URL)}")

    problems = []
    if not URL.startswith("mongodb+srv://") and not URL.startswith("mongodb://"):
        problems.append("does not start with mongodb:// or mongodb+srv://")
    if "<password>" in URL or "PASSWORD" in URL:
        problems.append("still contains the placeholder password")
    # An unescaped @ or / inside a password splits the URL in the wrong place.
    creds = URL.split("://", 1)[-1].split("@")[0]
    if creds.count(":") > 1:
        problems.append("the password looks unescaped - percent-encode @ : / ? "
                        "or regenerate an alphanumeric password")
    if problems:
        for p in problems:
            print(f"  ! {p}")
        sys.exit(1)

    client = AsyncIOMotorClient(URL, serverSelectionTimeoutMS=8000)
    try:
        await client.admin.command("ping")
    except Exception as e:
        print("\nCOULD NOT CONNECT\n")
        text = str(e)
        if "timed out" in text.lower() or "ServerSelectionTimeout" in type(e).__name__:
            print("  Most likely Network Access. Atlas allowlists only your own IP by")
            print("  default, and Render connects from a different, changing one.")
            print("  Atlas -> Network Access -> add 0.0.0.0/0, wait for ACTIVE, retry.")
        elif "auth" in text.lower():
            print("  Authentication failed: wrong username or password, or the password")
            print("  needs percent-encoding.")
        else:
            print(f"  {type(e).__name__}: {text[:300]}")
        sys.exit(1)

    info = await client.server_info()
    names = await client.list_database_names()
    print("\nCONNECTED")
    print(f"  MongoDB     : {info.get('version')}")
    print(f"  databases   : {', '.join(names) or '(none yet - normal for a new cluster)'}")

    target = os.environ.get("DB_NAME", "hyperfit360")
    if target in names:
        counts = {c: await client[target][c].count_documents({})
                  for c in await client[target].list_collection_names()}
        live = {k: v for k, v in counts.items() if v}
        print(f"  '{target}'  : {sum(live.values())} documents across {len(live)} collections")
        if live:
            print("\n  NOT EMPTY. The first deploy seeds content into this database;")
            print("  make sure this is the cluster you intend to use for production.")
    else:
        print(f"  '{target}'  : does not exist yet - the first deploy will create and seed it")

    print("\nGood to paste into Render as MONGO_URL.")
    print("Remove ATLAS_TEST_URL from backend/.env when you are done.")
    client.close()


if __name__ == "__main__":
    asyncio.run(main())
