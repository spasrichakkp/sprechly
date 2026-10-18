"""Windows behaviours the app must survive, reproduced on any OS."""

import mimetypes

from app.frontend import _pin_static_types


def test_static_types_win_over_a_registry_that_maps_js_to_text_plain(monkeypatch):
    # Windows' registry often says .js = text/plain; with nosniff no ES module would load.
    monkeypatch.setattr(mimetypes, "_db", None)
    mimetypes.init()
    mimetypes.add_type("text/plain", ".js")
    mimetypes.add_type("text/plain", ".css")

    _pin_static_types()

    assert mimetypes.guess_type("app.js")[0] == "text/javascript"
    assert mimetypes.guess_type("redesign.css")[0] == "text/css"
