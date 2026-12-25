import sys

from app_paths import child_command, run_child_if_requested


def test_child_command_from_source_and_exe(monkeypatch):
    assert child_command("ui")[1].endswith("ui.py")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert child_command("ui") == [sys.executable, "--child", "ui"]


def test_only_known_helpers_can_be_run():
    assert not run_child_if_requested(["app", "--child", "os"])
    assert not run_child_if_requested(["app"])
