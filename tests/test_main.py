from importlib.metadata import version

import pytest

from wp_rest_mcp import server


def test_version_flag_prints_version_and_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        server.main(["--version"])
    assert exc_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"wp-rest-mcp {version('wp-rest-mcp')}"


def test_no_args_runs_stdio_server(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class FakeServer:
        def run(self) -> None:
            calls.append("run")

    monkeypatch.setattr(server, "create_server", FakeServer)
    server.main([])
    assert calls == ["run"]


def test_unknown_flag_exits_with_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        server.main(["--nope"])
    assert exc_info.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err
