"""Cooperative cancellation and conservative per-operation memory admission."""
from dataclasses import dataclass
from threading import Event

class OperationCancelled(Exception):
    pass

class Cancellation:
    def __init__(self):
        self.event = Event()

    def cancel(self):
        self.event.set()

    @property
    def cancelled(self):
        return self.event.is_set()

    def check(self):
        if self.cancelled:
            raise OperationCancelled("Operation cancelled")

@dataclass(frozen=True)
class MemoryPolicy:
    budget_mib: int = 1024
    tile_pixels: int = 262144

    def __post_init__(self):
        if self.budget_mib < 64 or self.tile_pixels < 1:
            raise ValueError("Memory budget must be at least 64 MiB and tile size positive.")

    def check_image(self, width, height):
        if width <= 0 or height <= 0:
            raise ValueError("Image dimensions must be positive.")
        # Decoded source, display buffers, codec conversion, plus tile working arrays.
        estimate = width * height * 40 + min(width * height, self.tile_pixels) * 128
        if estimate > self.budget_mib * 1024 * 1024:
            raise ValueError(
                f"This {width:,} × {height:,} image needs an estimated {estimate / 2**20:.0f} MiB "
                f"per operation, above the {self.budget_mib} MiB limit. "
                "Use a smaller image or increase --memory-budget-mib if your computer has enough RAM."
            )
        return estimate

DEFAULT_POLICY = MemoryPolicy()

def checkpoint(cancel):
    if cancel is not None:
        cancel.check()
