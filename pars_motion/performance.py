"""Bounded, file-versioned caches. No disk writes or changes to source images."""
from collections import OrderedDict
from pathlib import Path
import stat
from time import time_ns


# Conservative quiet window for local filesystems with coarse stat timestamps.
# Do not trust a freshly observed timestamp as a content identity.
STAT_QUIET_NS = 2_000_000_000


def file_version(path):
    """Invalidate on replacement, editing, unlink/relink, or metadata changes."""
    try:
        p = Path(path)
        s = p.lstat()
        if not stat.S_ISREG(s.st_mode):
            return None
        return (str(p.absolute()), s.st_dev, s.st_ino, s.st_size,
                s.st_mtime_ns, s.st_ctime_ns)
    except OSError:
        return None


def cacheable_file_version(version):
    """Avoid racy-stat false hits when equal-size writes share a clock tick.

    Use both change and modification times. A freshly written file is hashed
    on each import until its timestamp is safely outside the quiet window.
    Established files still benefit from the bounded digest cache.
    """
    return version is not None and max(version[-2:]) < time_ns() - STAT_QUIET_NS


class BoundedCache:
    """LRU bounded by both weight (e.g. decoded bytes) and entry count."""
    def __init__(self, max_weight, max_entries):
        self.max_weight = max_weight
        self.max_entries = max_entries
        self.weight = 0
        self.data = OrderedDict()

    def get(self, key):
        if key not in self.data:
            return None
        self.data.move_to_end(key)
        return self.data[key][0]

    def put(self, key, value, weight=1):
        if key in self.data:
            self.weight -= self.data.pop(key)[1]
        if key is None or weight > self.max_weight or weight < 1:
            return
        self.data[key] = (value, weight)
        self.weight += weight
        while self.weight > self.max_weight or len(self.data) > self.max_entries:
            self.weight -= self.data.popitem(last=False)[1][1]

    def __len__(self):
        return len(self.data)
