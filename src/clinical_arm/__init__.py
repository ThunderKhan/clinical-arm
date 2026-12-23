"""Clinical ARM - Clinical Automated Research Mining.

Task 001 scope: project initialization and dataset feasibility for
ClinicalTrials.gov protocol extraction. No model training, no UI.
"""

__version__ = "0.1.0"


def ensure_utf8_console() -> None:
    """Make console printing safe on Windows (cp1252) and other locales."""
    import sys

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001 - best effort only
                pass
