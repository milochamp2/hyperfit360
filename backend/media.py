"""Cloudinary uploads for community photos and profile avatars.

Config comes from env (all optional at import time - a missing key must never stop
the module importing, or a handler that imports it turns into an unhandled 500):

  CLOUDINARY_CLOUD_NAME
  CLOUDINARY_API_KEY
  CLOUDINARY_API_SECRET

The app never sends images through this server. The client asks for a signed
upload, posts the file straight to Cloudinary, and hands back the resulting URL.
That keeps large uploads off our request path and means a slow phone connection
cannot tie up a worker.

Signatures are minted here rather than on the client because the API secret must
never leave the server - anyone holding it could upload anything to the account.
"""
import os
import hashlib
import logging
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(Path(__file__).parent / ".env")

logger = logging.getLogger("hyperfit.media")

CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
API_KEY = os.environ.get("CLOUDINARY_API_KEY")
API_SECRET = os.environ.get("CLOUDINARY_API_SECRET")

# Separate folders so a community photo and an avatar can be governed - and
# purged - independently.
FOLDER_COMMUNITY = "hyperfit/community"
FOLDER_AVATAR = "hyperfit/avatars"
FOLDER_EVENT = "hyperfit/events"

MAX_BYTES = 8 * 1024 * 1024          # a phone photo, not a RAW file


def configured() -> bool:
    return bool(CLOUD_NAME and API_KEY and API_SECRET)


def _require_config():
    if not configured():
        raise HTTPException(503, "Photo uploads are not set up on this server")


def status() -> dict:
    return {"configured": configured(), "cloud_name": CLOUD_NAME, "max_bytes": MAX_BYTES}


def sign_upload(folder: str, public_id: str) -> dict:
    """Everything the client needs to upload one file, and nothing more.

    The signature covers the folder and public_id, so a client cannot redirect
    the upload somewhere else or overwrite another member's image.
    """
    _require_config()
    ts = int(time.time())
    # Cloudinary signs the parameters sorted by key, joined as k=v pairs.
    params = {"folder": folder, "public_id": public_id, "timestamp": ts}
    to_sign = "&".join(f"{k}={params[k]}" for k in sorted(params))
    signature = hashlib.sha1((to_sign + API_SECRET).encode()).hexdigest()
    return {
        "url": f"https://api.cloudinary.com/v1_1/{CLOUD_NAME}/image/upload",
        "api_key": API_KEY,
        "timestamp": ts,
        "folder": folder,
        "public_id": public_id,
        "signature": signature,
    }


# Only URLs on our own Cloudinary account are ever stored: a client could
# otherwise hand back a link to anything at all and have the app render it.
_URL_RE = re.compile(r"^https://res\.cloudinary\.com/[A-Za-z0-9_-]+/image/upload/[\w/,.:-]+$")


def valid_url(url: str) -> bool:
    if not url or len(url) > 500:
        return False
    if not _URL_RE.match(url):
        return False
    return f"/{CLOUD_NAME}/" in url if CLOUD_NAME else False


def thumb(url: str, width: int = 400) -> str:
    """A resized variant, so a feed does not pull full-size images."""
    if not url or "/image/upload/" not in url:
        return url
    return url.replace("/image/upload/", f"/image/upload/c_limit,w_{width},q_auto,f_auto/", 1)
