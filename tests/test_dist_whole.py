"""The built pages are whole: every file web/dist/index.html names is in web/dist/assets. When web/dist is merged by
hand (index.html from one branch, the scripts from another), the browser shows a blank page and nothing says why.
The service and python -m server then say it in one sentence instead (found in the test merge of November 26, 2026)."""

from __future__ import annotations

import warnings

from server import __main__ as start
from server import app as service
from server import site

with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")
    from fastapi.testclient import TestClient

HOME = "http://127.0.0.1:8760"


def test_the_built_pages_in_the_repository_are_whole():
    assert site.missing() == [] and site.problem() != site.NOT_WHOLE


def test_a_page_that_names_a_missing_script_is_said_not_drawn_blank(tmp_path, monkeypatch, capsys):
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "index-present.css").write_text("body{}", encoding="utf-8")
    index = tmp_path / "index.html"
    index.write_text('<script type="module" crossorigin src="/assets/index-gone.js"></script>'
                     '<link rel="stylesheet" crossorigin href="/assets/index-present.css">', encoding="utf-8")
    monkeypatch.setattr(site, "INDEX", index)
    monkeypatch.setattr(site, "ASSETS", assets)
    assert site.missing() == ["index-gone.js"] and site.problem() == site.NOT_WHOLE
    page = TestClient(service.create_app(), base_url=HOME).get("/today")
    assert page.status_code == 503 and page.text == site.NOT_WHOLE
    assert start.main(["--port", "8837"]) == 1 and site.NOT_WHOLE in capsys.readouterr().out


def test_in_a_folder_that_is_not_a_clone_the_pages_sentences_do_not_say_git():
    """Found by the launch tester on November 28, 2026: the folder a teammate unzipped is not a clone."""
    for said in (site.not_built(False), site.not_whole(False)):
        assert "git" not in said and "npm" not in said
        assert said.endswith("unzip the file you were sent again and copy the folder web/dist from it into this folder, "
                             "or take it from the shared copy. Then start again.")
    assert site.not_built(False).startswith("The pages are missing from the folder web/dist. ")
    assert site.not_whole(False).startswith("The built pages name a file that is not in web/dist/assets, so the page would be blank. ")
    assert site.NOT_BUILT == site.not_built(True) and site.NOT_WHOLE == site.not_whole(True)  # the tests run in a clone
    assert "git checkout web/dist" in site.NOT_BUILT and "git checkout web/dist" in site.NOT_WHOLE
