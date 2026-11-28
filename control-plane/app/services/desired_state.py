from pathlib import Path

from pydantic import ConfigDict, TypeAdapter, ValidationError
from yaml import YAMLError, safe_load  # type: ignore[import-untyped]

from app.services.drift import StateFact

_manifest = TypeAdapter(
    list[StateFact], config=ConfigDict(extra="forbid", allow_inf_nan=False)
)


class ManifestError(ValueError):
    pass


def load_desired_state(path: Path) -> list[StateFact]:
    try:
        entries = _manifest.validate_python(safe_load(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeError) as error:
        raise ManifestError("Cannot read desired-state manifest") from error
    except (YAMLError, ValidationError) as error:
        raise ManifestError("Invalid desired-state manifest") from error

    if any(not entry.subject.strip() or not entry.key.strip() for entry in entries):
        raise ManifestError("Desired-state subject and key must be nonempty")
    if len(entries) != len({entry.identity for entry in entries}):
        raise ManifestError(
            "Duplicate source, subject and key in desired-state manifest"
        )
    return entries
