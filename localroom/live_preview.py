"""Bounded, display-aware preview resolution with timing hysteresis."""
import math


LEVELS = (512, 768, 1024, 1400)


class LivePreviewQuality:
    def __init__(self):
        self.display_edge = 1024
        self.current = None
        self.ms_per_pixel = None
        self.fast_frames = 0

    def reset(self):
        # Keep the current viewport when switching photos, forget image timings.
        self.current = None
        self.ms_per_pixel = None
        self.fast_frames = 0

    def set_display(self, width, height, pixel_ratio):
        if all(math.isfinite(v) and v > 0 for v in (width, height, pixel_ratio)):
            self.display_edge = min(1400, max(1, max(width, height) * pixel_ratio))

    def select(self, sources):
        ceiling = next((edge for edge in LEVELS if edge >= self.display_edge), 1400)
        choices = [edge for edge in LEVELS if edge <= ceiling]
        if self.current is None:
            self.current = min(1024, ceiling)
        self.current = min(self.current, ceiling)
        if self.ms_per_pixel is None:
            return self.current
        def predicted(edge):
            h, w = sources[edge].shape[:2]
            return h * w * self.ms_per_pixel
        # Drop promptly when slow. Promote only after sustained spare capacity,
        # with a separate threshold to avoid bouncing between adjacent levels.
        if predicted(self.current) > 95:
            self.current = next((edge for edge in reversed(choices)
                                 if predicted(edge) <= 95), choices[0])
            self.fast_frames = 0
        elif self.fast_frames >= 3:
            higher = [edge for edge in choices if edge > self.current and predicted(edge) <= 60]
            if higher:
                self.current = higher[0]
            self.fast_frames = 0
        return self.current

    def observe(self, elapsed_ms, shape):
        if not math.isfinite(elapsed_ms) or elapsed_ms <= 0:
            return
        h, w = shape[:2]
        cost = elapsed_ms / (h * w)
        self.ms_per_pixel = cost if self.ms_per_pixel is None else .65 * self.ms_per_pixel + .35 * cost
        self.fast_frames = self.fast_frames + 1 if elapsed_ms < 60 else 0
