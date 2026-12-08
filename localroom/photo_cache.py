"""Bounded cache of inactive decoded photos; edits are always loaded separately."""
from collections import OrderedDict
from pathlib import Path


def fingerprint(path):
    path = Path(path).resolve()
    stat = path.stat()
    return str(path), stat.st_size, stat.st_mtime_ns


class PhotoCache:
    def __init__(self, budget_bytes):
        self.budget = budget_bytes
        self.entries = OrderedDict()
        self.bytes = 0

    def take(self, key):
        # Drop older versions of a modified original.
        for old in list(self.entries):
            if old[0] == key[0] and old != key:
                self.bytes -= self.entries.pop(old)[1]
        value = self.entries.pop(key, None)
        if value is None:
            return None
        self.bytes -= value[1]
        return value[0]

    def put(self, key, bundle):
        if key is None:
            return
        self.take(key)
        preview, native, levels, _, thumbnail = bundle
        arrays = {id(a): a for a in (preview, native, thumbnail, *levels.values())}
        size = sum(a.nbytes for a in arrays.values())
        if size > self.budget:
            return
        while self.entries and self.bytes + size > self.budget:
            _, (_, removed) = self.entries.popitem(last=False)
            self.bytes -= removed
        self.entries[key] = (bundle, size)
        self.bytes += size
