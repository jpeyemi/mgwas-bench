"""Read single members of the SimPhyNI Zenodo archive with HTTP range requests.

The archive is 675 MB; the benchmark only needs ~130 MB of it, so members are
read in place instead of downloading the whole zip.
"""
from __future__ import annotations

import io
import ssl
import urllib.request
import zipfile

RECORD = "20345400"
DOI = "10.5281/zenodo.20345400"
URL = f"https://zenodo.org/api/records/{RECORD}/files/SimPhyNI-ProjectData-v2.zip/content"
ROOT = "SimPhyNI-ProjectData-v2/"


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class _RangeFile(io.RawIOBase):
    def __init__(self, url: str):
        self.url, self.pos, self.ctx = url, 0, _ssl_context()
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=60, context=self.ctx) as r:
            self.size = int(r.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else (self.pos + offset if whence == 1 else self.size + offset)
        return self.pos

    def tell(self):
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=300, context=self.ctx) as r:
                    data = r.read()
                break
            except OSError:
                if attempt == 3:
                    raise
        b[: len(data)] = data
        self.pos += len(data)
        return len(data)


def open_archive(url: str = URL) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BufferedReader(_RangeFile(url), buffer_size=1 << 20))
