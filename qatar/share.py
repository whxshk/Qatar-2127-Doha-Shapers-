"""Bounded, credentials-free URLs for reproducible public simulations."""
import base64
import binascii
import hashlib
import json
from urllib.parse import urlencode, urlsplit, urlunsplit

from .config import Config
from .engine import LEGACY_REVISION, MODEL_REVISION

PARAM = "qatar"
MAX_LENGTH = 4096


def inputs_key(result):
    raw = json.dumps(result["inputs"], separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def encode_share(result, run):
    if result["revision"] not in (MODEL_REVISION, LEGACY_REVISION) or result["config"]["mode"] != "sandbox" or run["repetition"] > 5:
        return None
    config = Config.model_validate({**result["config"], "ministers": [run["minister"]], "repeats": run["repetition"]})
    settings = config.model_dump(mode="json", exclude_defaults=True)
    settings.pop("utility_model", None)
    raw = [result["revision"], inputs_key(result), settings]
    return base64.urlsafe_b64encode(json.dumps(raw, ensure_ascii=False, separators=(",", ":")).encode()).decode().rstrip("=")


def decode_share(token):
    try:
        if not token or len(token) > MAX_LENGTH:
            raise ValueError
        raw = base64.b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
        revision, dataset, settings = json.loads(raw)
        if revision not in (MODEL_REVISION, LEGACY_REVISION) or not isinstance(dataset, str) or len(dataset) != 16:
            raise ValueError
        if not isinstance(settings, dict):
            raise ValueError
        config = Config.model_validate({**settings, "utility_model": "legacy" if revision == LEGACY_REVISION else "calibrated"})
        if config.mode != "sandbox" or len(config.ministers) != 1 or config.repeats > 5:
            raise ValueError
        return config, dataset
    except (ValueError, TypeError, RecursionError, UnicodeError, binascii.Error) as error:
        raise ValueError("This Qatar link is invalid or belongs to an older version.") from error


def share_url(url, token):
    parts = urlsplit(url or "")
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode({PARAM: token}), ""))
