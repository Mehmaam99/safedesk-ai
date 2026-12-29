from pathlib import Path

from streamlit.testing.v1 import AppTest

PROMPT = "Send reply to C101 subject Update body Your order shipped."
APP_FILE = str(Path(__file__).resolve().parents[1] / "app.py")


def _start_interrupt() -> AppTest:
    at = AppTest.from_file(APP_FILE, default_timeout=60)
    at.run()
    assert not at.exception
    at.chat_input[0].set_value(PROMPT).run()
    assert not at.exception
    assert len(at.warning) == 1
    return at


def test_hitl_ui_survives_radio_rerun_and_approves() -> None:
    at = _start_interrupt()
    at.radio[0].set_value("approve").run()
    assert len(at.warning) == 1  # panel must NOT vanish after radio widget rerun
    next(b for b in at.button if b.label == "Submit decision").click().run()
    assert not at.exception
    assert any("Reply ready for C101: Update | Your order shipped." in m.value for m in at.markdown)


def test_hitl_ui_edit_and_reject() -> None:
    at = _start_interrupt()
    at.radio[0].set_value("edit")
    at.text_area[0].set_value("EDITED IN UI TEST")
    next(b for b in at.button if b.label == "Submit decision").click().run()
    assert not at.exception
    assert any("EDITED IN UI TEST" in m.value for m in at.markdown)

    at2 = _start_interrupt()
    at2.radio[0].set_value("reject").run()
    assert len(at2.warning) == 1
    next(b for b in at2.button if b.label == "Submit decision").click().run()
    assert not at2.exception
    joined = " ".join(m.value for m in at2.markdown)
    assert "Rejected by human reviewer" in joined
    assert "Reply ready for C101" not in joined
