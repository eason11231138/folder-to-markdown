# -*- coding: utf-8 -*-
"""Path helper: source layout and PyInstaller frozen layout."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import paths  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_source_resource_dir_is_project_root():
    assert os.path.abspath(paths.resource_dir()) == os.path.abspath(BASE)
    assert os.path.isfile(paths.resource_path("i18n", "en.json"))
    assert os.path.isfile(paths.resource_path("assets", "icon.ico"))


def test_source_config_is_next_to_app():
    assert os.path.abspath(paths.config_path()) == os.path.join(os.path.abspath(BASE), "config.json")


def test_frozen_resources_use_meipass(monkeypatch, tmp_path):
    bundle = tmp_path / "bundle"
    (bundle / "i18n").mkdir(parents=True)
    (bundle / "assets").mkdir()
    (bundle / "i18n" / "en.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "folder-to-markdown.exe"))
    assert paths.resource_dir() == str(bundle)
    assert paths.resource_path("i18n", "en.json") == str(bundle / "i18n" / "en.json")


def test_frozen_config_next_to_exe_when_writable(monkeypatch, tmp_path):
    exe = tmp_path / "folder-to-markdown.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_internal"), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert paths.config_dir() == str(tmp_path)
    assert paths.config_path() == str(tmp_path / "config.json")


def test_frozen_config_falls_back_to_appdata(monkeypatch, tmp_path):
    exe_dir = tmp_path / "Program Files" / "folder-to-markdown"
    exe_dir.mkdir(parents=True)
    exe = exe_dir / "folder-to-markdown.exe"
    exe.write_bytes(b"")
    appdata = tmp_path / "AppData" / "Roaming"
    appdata.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setattr(paths, "_dir_writable", lambda path: False)
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setattr(sys, "platform", "win32")
    expected = appdata / "folder-to-markdown"
    assert paths.config_dir() == str(expected)
    assert expected.is_dir()
    assert paths.config_path() == str(expected / "config.json")


def test_version_and_selftest_flags():
    import subprocess
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    version = subprocess.run(
        [sys.executable, os.path.join(BASE, "app.py"), "--version"],
        cwd=BASE, capture_output=True, text=True, env=env, check=False,
    )
    assert version.returncode == 0
    assert "folder-to-markdown" in version.stdout
    assert "1.3.1" in version.stdout
    selftest = subprocess.run(
        [sys.executable, os.path.join(BASE, "app.py"), "--selftest"],
        cwd=BASE, capture_output=True, text=True, env=env, check=False,
    )
    assert selftest.returncode == 0
    assert "selftest ok" in selftest.stdout
