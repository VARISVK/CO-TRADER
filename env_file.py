"""Read and update the local .env file that holds the user's API keys."""

import os
import re
from typing import Dict, Optional

from dotenv import load_dotenv

# Quotes, whitespace, backslashes or "$" would corrupt the file or add extra variables.
_KEY_PATTERN = re.compile(r"[A-Za-z0-9+/=_.\-]{16,}")

_TEMPLATE = [
    "# CO-TRADER Configuration File\n",
    "# Add your API keys below\n",
    "\n",
    "# Binance API Keys (Required for trading features)\n",
    "BINANCE_API_KEY=\n",
    "BINANCE_API_SECRET=\n",
    "\n",
    "# Gemini AI API Key (Optional - for AI features)\n",
    "GEMINI_API_KEY=\n",
    "\n",
    "# Advanced Settings (Optional)\n",
    "# BASE_REST_URL=https://fapi.binance.com\n",
    "# BASE_WS_URL=wss://fstream.binance.com/ws\n",
    "\n",
]


def env_path() -> str:
    """The .env file the app saves to: in the folder the app is run from."""
    return os.path.join(os.getcwd(), ".env")


def load_env(override: bool = False) -> None:
    """Load .env from the run folder first, then from next to the source files."""
    load_dotenv(env_path(), override=override)
    load_dotenv()


def validate_keys(key: str, secret: str) -> Optional[str]:
    """Return an error message, or None if both keys are safe to save."""
    if not key or not secret:
        return "Keys cannot be empty."
    if not _KEY_PATTERN.fullmatch(key) or not _KEY_PATTERN.fullmatch(secret):
        return "Keys must be at least 16 characters, with no spaces or quotes."
    return None


def write_env(path: str, updates: Dict[str, str]) -> None:
    """Set the given variables in the file, keeping every other line.

    An existing file that cannot be read raises, so it is never overwritten.
    """
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    else:
        lines = list(_TEMPLATE)

    remaining = dict(updates)
    out = []
    for line in lines:
        name = line.partition("=")[0].strip()
        if not line.lstrip().startswith("#") and name in updates:
            out.append(f'{name}="{updates[name]}"\n')
            remaining.pop(name, None)
        else:
            out.append(line)
    if out and not out[-1].endswith("\n"):
        out[-1] += "\n"
    out.extend(f'{name}="{value}"\n' for name, value in remaining.items())

    # Owner-only on POSIX; Windows ignores the mode and uses the folder's permissions.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.writelines(out)
