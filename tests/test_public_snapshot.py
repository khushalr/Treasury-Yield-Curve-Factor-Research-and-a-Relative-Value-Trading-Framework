import pytest
from scripts import public_snapshot as public


def test_publication_guards(tmp_path, monkeypatch):
    row = {"meta": {"dates": {"cmt": "2026-10-23"}}, "quotes": [], "cmt": []}
    monkeypatch.setattr(public, "dataset", lambda _: row)
    assert public.public_data(tmp_path) == row
    with pytest.raises(ValueError, match="regress"):
        public.public_data(tmp_path, {"meta": {"dates": {"cmt": "2026-10-24"}}})
    row["quotes"] = [{"source": "fixture"}]
    with pytest.raises(ValueError, match="quote"):
        public.public_data(tmp_path)
    (tmp_path / "quotes.csv").touch()
    with pytest.raises(ValueError, match="quote file"):
        public.public_data(tmp_path)
