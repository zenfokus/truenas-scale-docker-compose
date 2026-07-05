import subprocess
from unittest.mock import patch

import pytest

from tdc import midclt


def _fake_run(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


@patch("tdc.midclt.shutil.which", return_value="/usr/bin/midclt")
@patch("tdc.midclt.subprocess.run")
def test_call_uses_job_flags_for_job_methods(mock_run, _mock_which):
    mock_run.return_value = _fake_run(stdout='{"state": "RUNNING"}')

    midclt.call("app.start", "myapp")

    cmd = mock_run.call_args.args[0]
    assert cmd[:5] == ["/usr/bin/midclt", "call", "-j", "-jp", "description"]
    assert cmd[5:] == ["app.start", '"myapp"']


@patch("tdc.midclt.shutil.which", return_value="/usr/bin/midclt")
@patch("tdc.midclt.subprocess.run")
def test_call_skips_job_flags_for_plain_methods(mock_run, _mock_which):
    mock_run.return_value = _fake_run(stdout="[]")

    midclt.call("app.query", [["custom_app", "=", True]])

    cmd = mock_run.call_args.args[0]
    assert cmd == ["/usr/bin/midclt", "call", "app.query", '[["custom_app", "=", true]]']


@patch("tdc.midclt.shutil.which", return_value="/usr/bin/midclt")
@patch("tdc.midclt.subprocess.run")
def test_call_raises_on_nonzero_exit(mock_run, _mock_which):
    mock_run.return_value = _fake_run(returncode=1, stdout="[ENOENT] App myapp does not exist")

    with pytest.raises(midclt.MidcltError, match="does not exist"):
        midclt.call("app.get_instance", "myapp")


@patch("tdc.midclt.shutil.which", return_value=None)
def test_call_raises_when_midclt_missing(_mock_which):
    with pytest.raises(midclt.MidcltNotFoundError):
        midclt.call("app.query", [])
