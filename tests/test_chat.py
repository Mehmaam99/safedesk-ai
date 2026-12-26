from safedesk.chat import reply


def test_reply_returns_string() -> None:
    assert "hello" in reply("hello")