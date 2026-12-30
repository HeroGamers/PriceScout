import os
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from pricescout_collectors.plugins import registry
from pricescout_collectors.project import ProjectCollector, modules

ENV = "PRICESCOUT_COLLECTOR_PATHS"
EXAMPLES = Path(__file__).parents[1] / "examples"


def test_project_validation(tmp_path):
    config = tmp_path / "pyproject.toml"
    config.write_text('[project]\n[tool.pricescout]\nmodules=["shop.py"]')
    with pytest.raises(ValueError, match="uv.lock"):
        modules(tmp_path)
    (tmp_path / "uv.lock").touch()
    for entry in ["[]", '["../outside"]', '["shop.py","./shop.py"]', '[""]']:
        config.write_text(f"[project]\n[tool.pricescout]\nmodules={entry}")
        with pytest.raises(ValueError, match="module"):
            modules(tmp_path)


def test_project_worker(tmp_path, monkeypatch):
    # Exercise the actual subprocess protocol with the test interpreter so
    # the normal suite doesn't need a populated uv wheel cache.
    (tmp_path / "pyproject.toml").write_text(
        '[project]\n[tool.pricescout]\nmodules=["first.py","second.py"]'
    )
    (tmp_path / "uv.lock").touch()
    module = (EXAMPLES / "local_shop.py").read_text()
    (tmp_path / "first.py").write_text(module)
    (tmp_path / "second.py").write_text(
        'print("plugin log")\n' + module.replace("localshop", "another")
    )
    monkeypatch.setenv(ENV, str(tmp_path))
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", "wrong")
    original = subprocess.run
    commands = []

    def execute(args, **kwargs):
        assert kwargs["cwd"] == tmp_path
        assert kwargs["env"]["UV_PROJECT_ENVIRONMENT"] == str(tmp_path / ".venv")
        assert "VIRTUAL_ENV" not in kwargs["env"]
        assert args[:4] == ["uv", "run", "--locked", "--no-dev"]
        commands.append(args)
        return original([sys.executable, *args[-2:]], **kwargs)

    monkeypatch.setattr(subprocess, "run", execute)
    sources = registry(offline=False)
    assert "--offline" not in commands[0]
    assert sources["dk.localshop"].domains == ("groceries",)
    shop = sources["dk.another"]
    assert isinstance(shop, ProjectCollector)
    fixture = (EXAMPLES / "local_shop.html").read_text()
    [offer] = shop.parse(fixture, date(2026, 12, 30))
    assert offer.observed == date(2026, 12, 30) and offer.price == 1995
    assert "--offline" in commands[-1]
    (tmp_path / "another.html").write_text(fixture)
    [cached] = shop.cached(tmp_path, datetime.now(ZoneInfo(shop.timezone)).date())
    assert cached.store == "another"
    assert "--offline" in commands[-1]
    (tmp_path / "second.py").write_text(module)
    with pytest.raises(ValueError, match="uv collector list failed"):
        registry()


@pytest.mark.skipif(
    not os.getenv("PRICESCOUT_TEST_UV"), reason="requires uv wheel cache"
)
def test_real_uv_project(tmp_path, monkeypatch):
    root = tmp_path / "private repo"
    shutil.copytree(
        Path(__file__).parents[4] / "examples/uv-shops",
        root,
        ignore=shutil.ignore_patterns(".venv", "__pycache__"),
    )
    monkeypatch.setenv(ENV, str(root))
    sources = registry()
    assert "dk.localshop" in sources
    tea = sources["dk.localtea"]
    assert isinstance(tea, ProjectCollector)
    [offer] = tea.parse((root / "tea.yaml").read_text(), date(2026, 12, 30))
    assert offer.price == 2750 and (root / ".venv").is_dir()
    cache = tmp_path / "environments"
    monkeypatch.setenv("PRICESCOUT_PLUGIN_ENVS", str(cache))
    assert "dk.localshop" in registry()
    assert len(list(cache.glob("*/pyvenv.cfg"))) == 1
    config = root / "pyproject.toml"
    config.write_text(
        config.read_text().replace('version = "0.1.0"', 'version = "0.2.0"')
    )
    before = (root / "uv.lock").read_bytes()
    with pytest.raises(ValueError, match="uv collector list failed"):
        registry()
    assert before == (root / "uv.lock").read_bytes()
