"""Lazy Community media. Only digest-verified public thumbnails go to disk."""
from collections import OrderedDict
import hashlib
import os
import re
import tempfile
from threading import RLock

from PySide6.QtCore import QObject, Signal, QSize, Qt
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider


class ThumbnailCache:
    maximum_bytes = 64 * 1024 * 1024
    maximum_files = 512

    def __init__(self, directory):
        self.directory = directory
        self._lock = RLock()
        self._inventory = None

    def read(self, digest):
        if not re.fullmatch("[0-9a-f]{64}", digest):
            return None
        try:
            with (self.directory / (digest + ".thumb")).open("rb") as stream:
                data = stream.read(2 * 1024 * 1024 + 1)
            if len(data) <= 2 * 1024 * 1024 and hashlib.sha256(data).hexdigest() == digest:
                return data
        except OSError:
            pass
        return None

    def write(self, digest, data):
        if hashlib.sha256(data).hexdigest() != digest:
            return
        with self._lock:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                if self._inventory is None:
                    entries = [(p.stat().st_mtime_ns, p, p.stat().st_size)
                               for p in self.directory.glob("*.thumb")
                               if re.fullmatch("[0-9a-f]{64}", p.stem)]
                    self._inventory = OrderedDict((p, size) for _, p, size in sorted(entries))
                target = self.directory / (digest + ".thumb")
                temp = tempfile.NamedTemporaryFile(dir=self.directory, delete=False)
                try:
                    with temp:
                        temp.write(data)
                    os.replace(temp.name, target)
                finally:
                    if os.path.exists(temp.name):
                        os.unlink(temp.name)
                files = self._inventory
                files[target] = len(data)
                files.move_to_end(target)
                while len(files) > self.maximum_files or sum(files.values()) > self.maximum_bytes:
                    oldest = next(iter(files))
                    oldest.unlink(missing_ok=True)
                    files.pop(oldest)
            except OSError:
                self._inventory = None  # Read-only or concurrently pruned cache.


class ImageRequests(QObject):
    requested = Signal(str)


class GalleryImages(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self.events = ImageRequests()
        self._images = OrderedDict()
        self._bytes = 0
        self._lock = RLock()
        self.maximum_bytes = 48 * 1024 * 1024

    def clear(self):
        with self._lock:
            self._images.clear()
            self._bytes = 0

    def put(self, key, image):
        with self._lock:
            old = self._images.pop(key, None)
            if old is not None:
                self._bytes -= old.sizeInBytes()
            self._images[key] = image
            self._bytes += image.sizeInBytes()
            while self._bytes > self.maximum_bytes and self._images:
                _, old = self._images.popitem(last=False)
                self._bytes -= old.sizeInBytes()

    def requestImage(self, ident, size, requested_size):
        key = ident.split("?", 1)[0]
        with self._lock:
            image = self._images.get(key)
            if image is not None:
                self._images.move_to_end(key)
                result = QImage(image)
            else:
                result = QImage(1, 1, QImage.Format_RGBA8888)
                result.fill(Qt.transparent)
        if image is None:
            self.events.requested.emit(key)
        size.setWidth(result.width())
        size.setHeight(result.height())
        return result
