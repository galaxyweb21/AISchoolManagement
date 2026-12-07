"""Single source of truth for the release number shown in the footer, /version/ and the Docker image."""
import os

VERSION = "1.2.1"
BUILD = (os.environ.get("APP_BUILD") or os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_SHA") or "dev")[:7]
