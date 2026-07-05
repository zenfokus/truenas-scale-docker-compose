from pathlib import Path

import pytest

from tdc import core


def test_sanitize_name_lowercases_and_replaces_invalid_chars():
    assert core.sanitize_name("My_App.v2") == "my-app-v2"


def test_sanitize_name_prefixes_when_starting_with_digit():
    assert core.sanitize_name("2fast2furious") == "app-2fast2furious"


def test_sanitize_name_rejects_empty_result():
    with pytest.raises(core.TdcError):
        core.sanitize_name("___")


def test_sanitize_name_truncates_long_names():
    name = core.sanitize_name("a" * 100)
    assert len(name) <= 40


def test_resolve_target_finds_compose_file_in_cwd(tmp_path, monkeypatch):
    project_dir = tmp_path / "duplicati"
    project_dir.mkdir()
    (project_dir / "compose.yml").write_text("services: {}\n")
    monkeypatch.chdir(project_dir)

    target = core.resolve_target(None, None)

    assert target.name == "duplicati"
    assert target.compose_file == (project_dir / "compose.yml").resolve()


def test_resolve_target_accepts_directory(tmp_path):
    project_dir = tmp_path / "myapp"
    project_dir.mkdir()
    (project_dir / "docker-compose.yml").write_text("services: {}\n")

    target = core.resolve_target(str(project_dir), None)

    assert target.name == "myapp"
    assert target.compose_file == (project_dir / "docker-compose.yml").resolve()


def test_resolve_target_accepts_explicit_file(tmp_path):
    compose_file = tmp_path / "stack.yml"
    compose_file.write_text("services: {}\n")

    target = core.resolve_target(str(compose_file), "custom-name")

    assert target.name == "custom-name"
    assert target.compose_file == compose_file.resolve()


def test_resolve_target_raises_when_no_compose_file(tmp_path):
    with pytest.raises(core.TdcError):
        core.resolve_target(str(tmp_path), None)


def test_resolve_target_raises_for_missing_path(tmp_path):
    with pytest.raises(core.TdcError):
        core.resolve_target(str(tmp_path / "nope"), None)


def test_build_wrapper_points_at_absolute_path():
    wrapper = core.build_wrapper(Path("/mnt/pool/docker-compose/duplicati/compose.yml"))

    assert wrapper == (
        "include:\n"
        "- path: /mnt/pool/docker-compose/duplicati/compose.yml\n"
        "services: {}\n"
    )
