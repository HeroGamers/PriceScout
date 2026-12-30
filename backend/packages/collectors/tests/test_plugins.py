import json
import os
import sys
from pathlib import Path

import pytest
from pricescout_collectors import COLLECTORS
from pricescout_collectors.cli import main
from pricescout_collectors.plugins import registry

EXAMPLES = Path(__file__).parents[1] / "examples"
ENV = "PRICESCOUT_COLLECTOR_PATHS"


def test_external_package_and_file(tmp_path, monkeypatch, capsys):
    package = tmp_path / "private repo"
    package.mkdir()
    module = (EXAMPLES / "local_shop.py").read_text()
    (package / "source.py").write_text(module)
    (package / "__init__.py").write_text(
        "from .source import PRICESCOUT_API, COLLECTORS"
    )
    other = tmp_path / "other.py"
    other.write_text(module.replace("localshop", "other"))
    monkeypatch.setenv(ENV, os.pathsep.join(map(str, (package, other))))
    monkeypatch.setattr(sys, "argv", ["pricescout", "collectors", "--json"])
    main()
    assert {row["id"] for row in json.loads(capsys.readouterr().out)} == set(
        COLLECTORS
    ) | {"dk.localshop", "dk.other"}
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pricescout",
            "collect",
            "dk.localshop",
            "--domain",
            "groceries",
            "--fixture",
            str(EXAMPLES / "local_shop.html"),
            "--day",
            "2026-12-30",
        ],
    )
    main()
    assert json.loads(capsys.readouterr().out)["price"] == 1995
    monkeypatch.delenv(ENV)
    assert "dk.localshop" not in registry()
    assert str(package) not in sys.path


def test_bad_configuration(tmp_path, monkeypatch):
    module = tmp_path / "test.py"
    monkeypatch.setenv(ENV, str(module))
    with pytest.raises(ValueError, match="expected a Python"):
        registry()
    module.write_text("PRICESCOUT_API = 2")
    with pytest.raises(ValueError, match="PRICESCOUT_API"):
        registry()
    module.write_text("from pricescout_collectors import COLLECTORS\nPRICESCOUT_API=1")
    with pytest.raises(ValueError, match="duplicate collectors"):
        registry()
    monkeypatch.setenv(ENV, os.pathsep)
    with pytest.raises(ValueError, match="Empty entry"):
        registry()
