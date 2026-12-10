"""Tests for xpdtools utility functions."""

import getpass

import pytest
from pygments.token import Token
from pytest_mock import MockerFixture

from xpd_tools.utils import ProposalIDPrompt, start_beamtime


def test_start_beamtime(
    mocker: MockerFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    """Test that start_beamtime suppresses prints.

    input/getpass prompts should still display.
    """

    mock_input = mocker.patch("builtins.input", return_value="testuser")
    mock_getpass = mocker.patch("getpass.getpass", return_value="testpass")

    sample_metadata = {
        "proposal": {
            "title": "Test Proposal",
            "type": "GU",
            "pi_name": "Test PI",
        }
    }

    def fake_sync_experiment(*args, **kwargs):
        # These prompts should still display (not suppressed by redirect_stdout)
        input("Username: ")
        getpass.getpass("Password: ")
        # Regular print output should be suppressed by redirect_stdout
        print("This should be suppressed")
        return sample_metadata

    mocker.patch(
        "xpd_tools.utils.sync_experiment",
        side_effect=fake_sync_experiment,
    )

    start_beamtime(123456)

    mock_input.assert_called_once_with("Username: ")
    mock_getpass.assert_called_once_with("Password: ")

    captured = capsys.readouterr()
    assert "This should be suppressed" not in captured.out
    assert "123456" in captured.out
    assert "Test Proposal" in captured.out
    assert "GU" in captured.out
    assert "Test PI" in captured.out


def test_start_beamtime_no_proposal(
    mocker: MockerFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    """Test start_beamtime when no proposal metadata is returned."""

    mocker.patch("builtins.input", return_value="testuser")
    mocker.patch("getpass.getpass", return_value="testpass")

    def fake_sync_experiment(*args, **kwargs):
        input("Username: ")
        getpass.getpass("Password: ")
        return {}

    mocker.patch(
        "xpd_tools.utils.sync_experiment",
        side_effect=fake_sync_experiment,
    )

    start_beamtime(999999)

    captured = capsys.readouterr()
    assert "999999" in captured.out


def test_proposal_id_prompt(mocker: MockerFixture) -> None:
    """Test ProposalIDPrompt formats prompt with proposal ID."""

    mock_shell = mocker.MagicMock()
    mock_shell.execution_count = 5

    mock_re = mocker.MagicMock()
    mock_re.md.get.return_value = "pass-123456"

    prompt = ProposalIDPrompt(mock_re, mock_shell)
    tokens = prompt.in_prompt_tokens()

    assert tokens == [
        (Token.Prompt, "pass-123456 ["),
        (Token.PromptNum, "5"),
        (Token.Prompt, "]: "),
    ]
    mock_re.md.get.assert_called_once_with("data_session", "N/A")


def test_proposal_id_prompt_no_session(mocker: MockerFixture) -> None:
    """Test that ProposalIDPrompt shows N/A when no data_session is set."""

    mock_shell = mocker.MagicMock()
    mock_shell.execution_count = 1

    mock_re = mocker.MagicMock()
    mock_re.md.get.return_value = "N/A"

    prompt = ProposalIDPrompt(mock_re, mock_shell)
    tokens = prompt.in_prompt_tokens()

    assert tokens == [
        (Token.Prompt, "N/A ["),
        (Token.PromptNum, "1"),
        (Token.Prompt, "]: "),
    ]


class _Thing:
    pass


def test_ensure_available_returns_passed_value():
    from xpd_tools.utils import ensure_available

    thing = _Thing()
    assert ensure_available(_Thing, thing, "thing") is thing


def test_ensure_available_rejects_wrong_type():
    from xpd_tools.utils import ensure_available

    with pytest.raises(TypeError, match="must be of type _Thing"):
        ensure_available(_Thing, 5, "thing")  # type: ignore[arg-type]


def test_ensure_available_looks_in_ipython_namespace(monkeypatch):
    from types import SimpleNamespace

    import xpd_tools.utils as utils

    thing = _Thing()
    shell = SimpleNamespace(user_ns={"panda1": thing, "other": 5})
    monkeypatch.setattr(utils, "get_ipython", lambda: shell)
    assert utils.ensure_available(_Thing, None, "panda1") is thing
    with pytest.raises(ValueError, match="none is named 'other'"):
        utils.ensure_available(_Thing, None, "other")


class _OtherThing:
    pass


def test_ensure_available_accepts_any_of_several_types(monkeypatch):
    from types import SimpleNamespace

    import xpd_tools.utils as utils

    # E.g. a fast shutter that is either nslsii's Shutter or XPD's FastShutter.
    other = _OtherThing()
    shell = SimpleNamespace(user_ns={"fast_shutter": other})
    monkeypatch.setattr(utils, "get_ipython", lambda: shell)
    types = (_Thing, _OtherThing)
    assert utils.ensure_available(types, None, "fast_shutter") is other
    with pytest.raises(TypeError, match="must be of type _Thing or _OtherThing"):
        utils.ensure_available(types, 5, "fast_shutter")  # type: ignore[arg-type]


def test_ensure_available_without_ipython(monkeypatch):
    import xpd_tools.utils as utils

    monkeypatch.setattr(utils, "get_ipython", lambda: None)
    with pytest.raises(ValueError, match="none is named 'panda1'"):
        utils.ensure_available(_Thing, None, "panda1")
