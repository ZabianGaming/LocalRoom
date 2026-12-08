"""Local interaction preferences, separate from photo edit recipes."""
from dataclasses import dataclass, asdict, field
from pathlib import Path
import json
import os
import tempfile

TOOL_DEFAULTS = {'crop': 'R', 'spot': 'Q', 'red_eye': '', 'graduated': 'M', 'radial': 'Shift+M', 'brush': 'K'}

@dataclass(frozen=True)
class Preferences:
    wheel_adjusts_controls: bool = False
    expanded_groups: dict[str, bool] = field(default_factory=dict)
    tool_shortcuts: dict[str, str] = field(default_factory=lambda: dict(TOOL_DEFAULTS))

    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != 1 or type(data.get("wheel_adjusts_controls")) is not bool:
            raise ValueError("Unsupported preferences file")
        groups = data.get("expanded_groups", {})
        if not isinstance(groups, dict) or any(not isinstance(k, str) or type(v) is not bool for k, v in groups.items()):
            raise ValueError("Invalid expanded group preferences")
        if 'color' in groups and 'presence' not in groups:
            groups = {**groups, 'presence': groups['color']}
        shortcuts = data.get('tool_shortcuts', {})
        if not isinstance(shortcuts, dict) or any(k not in TOOL_DEFAULTS or not isinstance(v, str) for k, v in shortcuts.items()):
            raise ValueError('Invalid tool shortcuts')
        return cls(data["wheel_adjusts_controls"], groups, {**TOOL_DEFAULTS, **shortcuts})

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".preferences-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"schema": 1, **asdict(self)}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
