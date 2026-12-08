"""Versioned recipes and deterministic, branching edit history."""
from dataclasses import asdict, dataclass
import json
import math
from .grading import DEFAULT as GRADING_DEFAULT, SPECS as GRADING_SPECS
from .detail import DEFAULT as DETAIL_DEFAULT, SPECS as DETAIL_SPECS
from .effects import DEFAULT as EFFECTS_DEFAULT, SPECS as EFFECTS_SPECS
from .corrections import TABLES as CORRECTION_TABLES, DEFAULTS as CORRECTION_DEFAULTS
from .retouch import Retouch

# name: (minimum, maximum, step)
CONTROLS = {
    "temperature": (-100, 100, 1), "tint": (-100, 100, 1),
    "exposure": (-5, 5, 0.05), "contrast": (-100, 100, 1),
    "highlights": (-100, 100, 1), "shadows": (-100, 100, 1),
    "whites": (-100, 100, 1), "blacks": (-100, 100, 1),
    "vibrance": (-100, 100, 1), "saturation": (-100, 100, 1),
    "clarity": (-100, 100, 1),
}

@dataclass(frozen=True)
class Recipe:
    engine_version: int = 1
    tone_version: int = 2
    temperature: float = 0
    tint: float = 0
    exposure: float = 0
    contrast: float = 0
    highlights: float = 0
    shadows: float = 0
    whites: float = 0
    blacks: float = 0
    vibrance: float = 0
    saturation: float = 0
    clarity: float = 0
    hsl: tuple = ((0,)*8,)*3
    grading: tuple = GRADING_DEFAULT
    detail: tuple = DETAIL_DEFAULT
    effects: tuple = EFFECTS_DEFAULT
    lens: tuple = CORRECTION_DEFAULTS['lens']
    transform: tuple = CORRECTION_DEFAULTS['transform']
    calibration: tuple = CORRECTION_DEFAULTS['calibration']
    constrain_crop: bool = False
    vignette_style: int = 0
    curves: tuple = (((0, 0), (1, 1)),) * 4
    crop: tuple = (0, 0, 1, 1)
    rotation: int = 0
    flip_horizontal: bool = False
    flip_vertical: bool = False
    straighten: float = 0
    retouches: tuple = ()

    def __post_init__(self):
        operations=tuple(r if isinstance(r,Retouch) else Retouch(**r) for r in self.retouches)
        if len(operations)>256:raise ValueError('At most 256 retouch strokes are supported per photo')
        object.__setattr__(self,'retouches',operations)
        for name,specs in CORRECTION_TABLES.items():
            values=tuple(getattr(self,name))
            if len(values)!=len(specs) or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not s['low']<=v<=s['high'] for v,s in zip(values,specs)):
                raise ValueError(f'Invalid {name} settings')
            object.__setattr__(self,name,values)
        if type(self.constrain_crop) is not bool:raise ValueError('Invalid Constrain Crop setting')
        effects=tuple(self.effects)
        if len(effects)!=8 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not s['low']<=v<=s['high'] for v,s in zip(effects,EFFECTS_SPECS)):
            raise ValueError('Invalid Effects settings')
        if type(self.vignette_style) is not int or self.vignette_style not in range(3):raise ValueError('Invalid vignette style')
        object.__setattr__(self,'effects',effects)
        detail=tuple(self.detail)
        if len(detail)!=10 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not s['low']<=v<=s['high'] for v,s in zip(detail,DETAIL_SPECS)):
            raise ValueError('Invalid detail settings')
        object.__setattr__(self,'detail',detail)
        grading=tuple(self.grading)
        if len(grading)!=14 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not s['low']<=v<=s['high'] for v,s in zip(grading,GRADING_SPECS)):
            raise ValueError('Invalid color grading settings')
        object.__setattr__(self,'grading',grading)
        hsl = tuple(tuple(row) for row in self.hsl)
        if len(hsl) != 3 or any(len(row) != 8 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not -100 <= v <= 100 for v in row) for row in hsl):
            raise ValueError('Invalid HSL mixer settings')
        object.__setattr__(self, 'hsl', hsl)
        curves = tuple(tuple(tuple(p) for p in curve) for curve in self.curves)
        if len(curves) != 4:
            raise ValueError('Four tone curves are required')
        for curve in curves:
            if not 2 <= len(curve) <= 32 or any(len(p) != 2 or any(not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1 for v in p) for p in curve):
                raise ValueError('Invalid tone curve points')
            if curve[0][0] != 0 or curve[-1][0] != 1 or any(b[0]-a[0] < .001 for a,b in zip(curve, curve[1:])):
                raise ValueError('Tone curve inputs must increase from zero to one')
        object.__setattr__(self, 'curves', curves)
        object.__setattr__(self, 'crop', tuple(self.crop))
        if len(self.crop) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in self.crop):
            raise ValueError('Invalid crop')
        x, y, w, h = self.crop
        if min(x, y) < 0 or min(w, h) <= 0 or x+w > 1.00000001 or y+h > 1.00000001:
            raise ValueError('Crop must be inside the image')
        if type(self.rotation) is not int or self.rotation not in range(4):
            raise ValueError('Invalid rotation')
        if type(self.flip_horizontal) is not bool or type(self.flip_vertical) is not bool:
            raise ValueError('Invalid flip')
        if not math.isfinite(self.straighten) or not -45 <= self.straighten <= 45:
            raise ValueError('Straighten must be between -45 and 45 degrees')
        if self.engine_version != 1:
            raise ValueError(f"Unsupported processing version: {self.engine_version}")
        if self.tone_version not in (1, 2):
            raise ValueError("Unsupported tone response version")
        for name, (low, high, _) in CONTROLS.items():
            value = getattr(self, name)
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"Invalid {name}: {value}")

class History:
    def __init__(self, entries=None, cursor=None):
        self.entries = entries if entries is not None else [("Original", Recipe())]
        self.cursor = len(self.entries) - 1 if cursor is None else cursor
        if not self.entries or not 0 <= self.cursor < len(self.entries):
            raise ValueError("Invalid history cursor")

    @property
    def current(self):
        return self.entries[self.cursor][1]

    def commit(self, label, recipe):
        if recipe != self.current:
            self.entries = self.entries[:self.cursor + 1] + [(label, recipe)]
            self.cursor += 1

    def move(self, delta):
        self.cursor = max(0, min(len(self.entries) - 1, self.cursor + delta))

    def dumps(self):
        return json.dumps({"schema": 1, "cursor": self.cursor,
                           "entries": [(label, asdict(recipe)) for label, recipe in self.entries]})

    @classmethod
    def loads(cls, value):
        data = json.loads(value)
        if data["schema"] != 1:
            raise ValueError("Unsupported history schema")
        return cls([(label, Recipe(**{"tone_version": 1, **recipe})) for label, recipe in data["entries"]], data["cursor"])
