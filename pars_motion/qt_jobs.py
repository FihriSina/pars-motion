"""One-shot Qt jobs; only plain data or QImage crosses the thread boundary."""
from PyQt6.QtCore import QObject, QRunnable, pyqtSignal, QSize, Qt
from PyQt6.QtGui import QImageReader
from .performance import file_version


class JobSignals(QObject):
    finished = pyqtSignal(object, object)


class Job(QRunnable):
    def __init__(self, function):
        super().__init__()
        self.function = function
        self.signals = JobSignals()

    def run(self):
        try:
            result = self.function()
        except Exception as error:
            self.signals.finished.emit(None, str(error))
        else:
            self.signals.finished.emit(result, None)


def decode_thumbnail(path, version, width=180, height=102):
    if version is None or file_version(path) != version:
        return path, version, None
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or not reader.canRead():
        return path, version, None
    size.scale(QSize(width, height), Qt.AspectRatioMode.KeepAspectRatio)
    reader.setScaledSize(size)
    image = reader.read()
    if image.isNull() or file_version(path) != version:
        return path, version, None
    return path, version, image
