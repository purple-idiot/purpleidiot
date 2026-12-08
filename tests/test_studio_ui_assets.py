"""Packaging and structure checks for the local Studio frontend."""

from importlib import resources


def test_studio_frontend_assets_are_packaged():
    studio = resources.files("idiot.studio").joinpath("static")
    for asset in ("index.html", "studio.css", "studio.js", "quenting.html", "quenting.js", "quenting-studio.html", "quenting-studio.js", "quenting-results.html", "quenting-results.js", "quenting-jobs.html", "quenting-adapters.html", "quenting-adapters.js", "eda.html", "eda.js"):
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
    assert 'href="/eda"' in html
    eda_html = studio.joinpath("eda.html").read_text(encoding="utf-8")
    assert 'id="eda-adapter"' in eda_html
    assert 'id="validate-eda-request"' in eda_html
    eda_js = studio.joinpath("eda.js").read_text(encoding="utf-8")
    assert '/api/eda/tools' in eda_js
    assert '/validate' in eda_js
    assert 'id="submit-eda-job"' in eda_html
    assert 'id="eda-job-list"' in eda_html
    assert 'id="eda-job-detail"' in eda_html
    assert 'id="start-engineering-loop"' in eda_html
    assert 'id="engineering-diagnostics"' in eda_html
    assert 'id="engineering-loop-assessment"' in eda_html
    assert '/api/eda/jobs' in eda_js
    assert '/cancel' in eda_js
    assert '/refresh' in eda_js
    assert '/evidence' in eda_js
    assert '/api/eda/engineering/policies' in eda_js
    assert '/api/eda/diagnostics' in eda_js
    assert '/api/eda/engineering-loops' in eda_js
    assert 'APPROVE' in eda_js
    assert 'id="character-name"' in html


def test_quenting_adapter_workspace_has_accessible_management_controls():
    studio = resources.files("idiot.studio").joinpath("static")
    html = studio.joinpath("quenting-adapters.html").read_text(encoding="utf-8")
    script = studio.joinpath("quenting-adapters.js").read_text(encoding="utf-8")
    assert 'for="adapter-id"' in html
    assert 'aria-live="polite"' in html
    assert 'id="gate"' in html
    assert 'release-gate' in script
    assert 'addEventListener("submit"' in script
