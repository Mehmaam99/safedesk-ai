"""Model factory. Switch providers via MODEL in .env."""
from __future__ import annotations

from langchain.chat_models import init_chat_model

from safedesk.config import settings
from safedesk.fake_model import FakeModel


def get_model(model_name: str | None = None):
    name = model_name or settings.model
    if name == "fake":
        return FakeModel()
    return init_chat_model(name)