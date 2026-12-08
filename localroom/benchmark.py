"""Offline repeatable CPU baseline: python -m localroom.benchmark PHOTO."""
import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import platform
from time import perf_counter
import numpy as np
from .imaging import decode, preview_source, render, process, to_display
from .state import Recipe

def peak_working_set():
    if platform.system() != "Windows":
        return None
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    *[(name, ctypes.c_size_t) for name in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return round(counters.PeakWorkingSetSize / 2**20, 2)

def benchmark(path, iterations=12):
    started = perf_counter()
    source = decode(path)
    decode_ms = (perf_counter() - started) * 1000
    preview = preview_source(source)
    recipe = Recipe(exposure=0.35, highlights=-25, shadows=30, vibrance=15)
    render(preview, recipe)  # Warm the code path; disk/OS cache state is uncontrolled.
    samples = []
    for i in range(iterations):
        started = perf_counter()
        render(preview, Recipe(exposure=i / iterations, highlights=-25, shadows=30, vibrance=15))
        samples.append((perf_counter() - started) * 1000)
    started = perf_counter()
    render(source, recipe)
    full_ms = (perf_counter() - started) * 1000
    # Verify pixel identity on a bounded region against the original full-frame formula.
    region = source[:513, :513]
    reference = np.rint(to_display(process(region, recipe)) * 255).astype(np.uint8)
    delta = np.abs(render(region, recipe).astype(int) - reference.astype(int))
    return {"file": Path(path).name, "dimensions": [source.shape[1], source.shape[0]],
            "python": platform.python_version(), "platform": platform.platform(),
            "iterations": iterations, "decode_ms": round(decode_ms, 2),
            "preview_dimensions": [preview.shape[1], preview.shape[0]],
            "preview_render_p50_ms": round(float(np.percentile(samples, 50)), 2),
            "preview_render_p95_ms": round(float(np.percentile(samples, 95)), 2),
            "native_render_ms": round(full_ms, 2), "max_reference_error_8bit": int(delta.max()),
            "peak_process_working_set_mib": peak_working_set(),
            "notes": "CPU processing only; excludes UI upload/histogram. OS file cache uncontrolled. Memory is process peak, not a per-image budget guarantee."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photo", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--iterations", type=int, default=12)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    result = json.dumps(benchmark(args.photo, args.iterations), indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result + "\n", encoding="utf-8")
    print(result)

if __name__ == "__main__":
    main()
