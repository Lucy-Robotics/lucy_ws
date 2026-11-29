import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from ci_panel_viewer import watch_model


class FakeSocket:
    def __init__(self):
        self.handlers = {}

    def on(self, event, handler):
        self.handlers[event] = handler


class FakePage:
    def __init__(self):
        self.handlers = {}

    def on(self, event, handler):
        self.handlers[event] = handler


def received(frames):
    page, socket = FakePage(), FakeSocket()
    model = watch_model(page)
    page.handlers["websocket"](socket)
    for frame in frames:
        socket.handlers["framereceived"](frame)
    return model["replies"]


def test_mesh_replies_are_counted_with_the_slashes_rosbridge_escapes():
    assert received(['{"op": "service_response", "service": "\\/mesh\\/get", "values": {}}']) == 1


def test_mesh_replies_are_counted_with_plain_slashes():
    assert received(['{"op": "service_response", "service": "/mesh/get", "values": {}}']) == 1


def test_other_frames_are_not_counted():
    frames = [
        '{"op": "publish", "topic": "\\/mesh\\/get"}',
        '{"op": "service_response", "service": "\\/config\\/get", "values": {}}',
        b"binary",
    ]
    assert received(frames) == 0
