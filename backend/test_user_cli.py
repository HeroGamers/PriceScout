import io
import sys

import pytest

import access
import user_cli


def test_add_user_and_login(tmp_path, monkeypatch, capsys):
    path = tmp_path / "data/users.toml"
    monkeypatch.setattr(sys, "stdin", io.StringIO("a test password\n"))
    user_cli.main(
        [
            "add",
            "alice.dk",
            "--group",
            "family",
            "--group",
            "staff",
            "--password-stdin",
        ],
        path,
    )
    assert path.stat().st_mode & 0o077 == 0
    original = path.read_bytes()
    assert b"a test password" not in original
    assert "a test password" not in capsys.readouterr().out
    alice = access.users(path)["alice.dk"]
    assert alice["groups"] == ["family", "staff"]
    assert access.verify(alice, "a test password")

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "friends, family")
    monkeypatch.setattr(user_cli.getpass, "getpass", lambda prompt: "second password")
    user_cli.main(["add", "bob"], path)
    assert path.read_bytes().startswith(original)
    assert access.users(path)["bob"]["groups"] == ["friends", "family"]
    before = path.read_bytes()
    with pytest.raises(SystemExit):
        user_cli.main(["add", "alice.dk"], path)
    assert path.read_bytes() == before


def test_bad_input_preserves_accounts(tmp_path, monkeypatch, capsys):
    path = tmp_path / "users.toml"
    path.write_text("invalid TOML")
    monkeypatch.setattr(sys, "stdin", io.StringIO("password\n"))
    monkeypatch.setattr(user_cli, "password_hash", lambda password: "unused")
    for args in [
        ["alice", "secret-value"],
        ["alice", "--password-stdin"],
        ["alice", "--group", "family", "--password-stdin"],
    ]:
        with pytest.raises(SystemExit):
            user_cli.main(["add", *args], path)
    assert "secret-value" not in capsys.readouterr().err
    assert path.read_text() == "invalid TOML"
    assert not path.with_suffix(".lock").exists()
