"""Packaging and structure checks for the local Studio frontend."""

from importlib import resources


def test_studio_frontend_assets_are_packaged():
    studio = resources.files("idiot.studio").joinpath("static")
    for asset in ("index.html", "studio.css", "studio.js", "quenting.html", "quenting.js", "quenting-studio.html", "quenting-studio.js", "quenting-results.html", "quenting-results.js", "quenting-jobs.html"):
        assert studio.joinpath(asset).is_file()


def test_studio_html_exposes_dashboard_and_character_workspace():
    html = (
        resources.files("idiot.studio")
        .joinpath("static", "index.html")
        .read_text(encoding="utf-8")
    )
    assert 'id="home-page"' in html
    assert 'id="creative-page"' in html
    assert 'id="prompt"' in html
    assert 'href="/quenting/studio"' in html
    assert 'id="character-name"' in html
