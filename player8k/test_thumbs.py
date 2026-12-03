"""thumbs.py 자체 점검: python test_thumbs.py <영상1> <영상2> ...
각 영상의 썸네일이 만들어지고(가로 320px), 세로 영상은 세로 모양인지 확인한다."""
import os
import sys
import time

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QImage

from thumbs import Thumbs

files = [QUrl.fromLocalFile(os.path.abspath(p)).toString() for p in sys.argv[1:]]
assert files, "영상 경로를 인자로 주세요"
app = QGuiApplication([])
t = Thumbs()
done = {}
t.ready.connect(lambda v, th: done.__setitem__(v, th))
t0 = time.time()
for u in files:
    th = t.thumb(u)
    if th:
        done[u] = th                       # 이미 캐시에 있음
QTimer.singleShot(60_000, app.quit)
chk = QTimer(); chk.timeout.connect(lambda: len(done) == len(files) and app.quit()); chk.start(100)
app.exec()

ok = 0
for u in files:
    th = done.get(u, "")
    img = QImage(QUrl(th).toLocalFile()) if th else QImage()
    shape = "세로" if img.height() > img.width() else "가로"
    print(f"{os.path.basename(QUrl(u).toLocalFile())}: {'성공' if not img.isNull() else '실패'} {img.width()}x{img.height()} ({shape})")
    ok += (not img.isNull() and img.width() == 320)
print(f"{ok}/{len(files)} 성공, {time.time() - t0:.1f}초")
assert ok == len(files), "썸네일을 만들지 못한 파일이 있음"
