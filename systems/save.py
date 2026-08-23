"""Tiny persistence layer: stores the player's best score in a JSON file in the
user's home directory. Pure functions with an injectable path so they're unit
testable and never crash the game on a bad/missing/corrupt file."""

import json
import os

DEFAULT_SAVE_PATH = os.path.join(os.path.expanduser("~"), ".lumen_save.json")


def load_high_score(path=DEFAULT_SAVE_PATH):
    """Return the stored high score, or 0 if the file is missing or unreadable."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return 0
        return int(data.get("high_score", 0))
    except (OSError, ValueError, TypeError, AttributeError, json.JSONDecodeError):
        return 0


def save_high_score(score, path=DEFAULT_SAVE_PATH):
    """Persist ``score`` as the new high score if it beats the stored one.
    Returns the resulting high score (existing or updated)."""
    best = load_high_score(path)
    if score > best:
        best = score
        try:
            with open(path, "w", encoding="utf-8") as f:
                # versioned schema so future formats can migrate old files
                json.dump({"version": 1, "high_score": best}, f)
        except OSError:
            pass   # a failed save should never take the game down
    return best
