import pytest

from fairstay import kontingent


@pytest.fixture(autouse=True)
def kein_serpapi_konto(monkeypatch):
    """Tests never ask SerpApi's Account API: the quota counts as unreadable unless a test gives an answer."""
    def abruf(schluessel):
        raise RuntimeError("kein Netz im Test")
    monkeypatch.setattr(kontingent, "konto_abruf", abruf)
