"""폴더 바로보기용 썸네일: 숨은 재생기로 한 장씩 뽑아 JPG 로 캐시한다 (HEVC 포함, 회전 반영).

QML 은 화면에 보이는 칸만 thumb(url) 을 부르므로, 수백 개 폴더도 보이는 것부터 만들어진다.
"""
import hashlib
import os

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

THUMB_W = 320
TIMEOUT_MS = 6000            # 이 안에 장면을 못 얻으면 건너뜀 (깨진 파일 등)


def cache_dir():
    d = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Player64X", "thumbs")
    os.makedirs(d, exist_ok=True)
    return d


class Thumbs(QObject):
    ready = Signal(str, str)          # 영상 url, 썸네일 url (FAILED 면 실패)
    FAILED = "-"

    def __init__(self):
        super().__init__()
        self._queue = []
        self._cur = None
        self._target_us = 0
        self._frames = 0
        self._failed = set()
        self._player = QMediaPlayer(self)     # 소리 출력 없음 → 조용히 디코딩만
        self._sink = QVideoSink(self)
        self._player.setVideoSink(self._sink)
        self._sink.videoFrameChanged.connect(self._on_frame)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(lambda *a: self._finish(""))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(TIMEOUT_MS)
        self._timer.timeout.connect(lambda: self._finish(""))

    @staticmethod
    def _cache_path(url):
        p = QUrl(url).toLocalFile()
        try:
            st = os.stat(p)
        except OSError:
            return None
        key = f"{os.path.normcase(p)}|{st.st_size}|{int(st.st_mtime)}"
        return os.path.join(cache_dir(), hashlib.sha1(key.encode("utf-8")).hexdigest() + ".jpg")

    @Slot(str, result=str)
    def thumb(self, url):
        """있으면 썸네일 url, 실패·없는 파일이면 FAILED, 아니면 "" 를 돌려주고 만들기를 맨 앞에 예약 (끝나면 ready)"""
        path = self._cache_path(url)
        if path and os.path.isfile(path):
            return QUrl.fromLocalFile(path).toString()
        if url in self._failed or path is None:
            return self.FAILED
        if url in self._queue:
            self._queue.remove(url)
        if url != self._cur:
            self._queue.insert(0, url)       # 지금 화면에 보이는 칸을 먼저
        self._next()
        return ""

    @Slot()
    def clear(self):
        """폴더 보기를 닫으면 남은 예약을 버린다"""
        self._queue.clear()

    def _next(self):
        if self._cur is not None or not self._queue:
            return
        self._cur = self._queue.pop(0)
        self._frames = 0
        self._target_us = 0
        self._timer.start()
        self._player.setSource(QUrl(self._cur))
        self._player.play()

    def _on_status(self, st):
        if self._cur is None:
            return
        if st == QMediaPlayer.LoadedMedia or st == QMediaPlayer.BufferedMedia:
            dur = self._player.duration()
            if self._target_us == 0 and dur > 3000:     # 첫 화면은 검은 경우가 많아 조금 뒤 장면을 쓴다
                t = min(1500, dur // 4)
                self._target_us = t * 1000
                self._player.setPosition(t)
        elif st == QMediaPlayer.InvalidMedia:
            self._finish("")

    def _on_frame(self, f):
        if self._cur is None or not f.isValid():
            return
        self._frames += 1
        if f.startTime() < self._target_us - 50_000 and self._frames < 40:
            return
        img = f.toImage()                     # 회전 정보가 반영된 이미지
        if img.isNull():
            return
        img = img.scaledToWidth(THUMB_W, Qt.SmoothTransformation)
        path = self._cache_path(self._cur)
        ok = path is not None and img.save(path, "JPG", 80)
        self._finish(QUrl.fromLocalFile(path).toString() if ok else "")

    def _finish(self, thumb_url):
        if self._cur is None:
            return
        url, self._cur = self._cur, None
        self._timer.stop()
        self._player.stop()
        if not thumb_url:
            self._failed.add(url)
        self.ready.emit(url, thumb_url or self.FAILED)
        QTimer.singleShot(0, self._next)
