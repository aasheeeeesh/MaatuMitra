from unittest.mock import MagicMock

import pytest

from integration import apiserver


def test_occupied_port_is_refused_before_starting_or_contacting_an_api(tmp_path, monkeypatch):
    listener = MagicMock()
    listener.__enter__.return_value.bind.side_effect = OSError("address in use")
    monkeypatch.setattr(apiserver.socket, "socket", lambda: listener)
    process = MagicMock()
    request = MagicMock()
    monkeypatch.setattr(apiserver.subprocess, "Popen", process)
    monkeypatch.setattr(apiserver.httpx, "get", request)
    with pytest.raises(RuntimeError, match="unavailable"):
        with apiserver.api(18081, [], tmp_path, tmp_path / "api.log"):
            pytest.fail("Occupied-port server was adopted")
    process.assert_not_called()
    request.assert_not_called()
