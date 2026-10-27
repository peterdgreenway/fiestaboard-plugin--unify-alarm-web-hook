"""Tests for unify_alarm_web_hook plugin."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

fake_base = ModuleType("src.plugins.base")


class PluginBase:
    def __init__(self, manifest=None):
        self.manifest = manifest or {}
        self.config = {}

    def clear_cache(self):
        pass


class PluginResult:
    def __init__(self, available=True, data=None, error=None):
        self.available = available
        self.data = data or {}
        self.error = error


fake_base.PluginBase = PluginBase
fake_base.PluginResult = PluginResult
sys.modules.setdefault("src", ModuleType("src"))
sys.modules.setdefault("src.plugins", ModuleType("src.plugins"))
sys.modules["src.plugins.base"] = fake_base

spec = importlib.util.spec_from_file_location(
    "unify_alarm_web_hook", Path(__file__).resolve().parent.parent / "__init__.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_plugin_id():
    assert mod.UnifyAlarmWebHookPlugin({}).plugin_id == "unify_alarm_web_hook"


def test_parse_simple_alarm():
    s = mod._parse_unifi_payload({"alarm": True, "name": "Front door", "severity": "high"})
    assert s["active"] is True
    assert s["name"] == "Front door"


def test_parse_clear():
    s = mod._parse_unifi_payload({"alarm": False, "name": "System"})
    assert s["active"] is False


def test_parse_event_string():
    s = mod._parse_unifi_payload({"event": "alarm.triggered", "name": "Motion"})
    assert s["active"] is True


def test_note_tiles():
    block, r1, r2, r3, c1, c2 = mod._format_note(
        {"active": True, "name": "Front door", "severity": "high", "zone": "Entrance"}
    )
    assert mod._tile_len(r1) <= 15
    assert len(r2) == 15
    assert len(r3) == 15
    assert "ALARM" in r1


def test_fetch_from_file(tmp_path):
    f = tmp_path / "alarm.json"
    f.write_text(json.dumps({"alarm": True, "name": "Gate", "severity": "high"}))
    p = mod.UnifyAlarmWebHookPlugin({})
    p.config = {"state_file": str(f), "refresh_seconds": 15}
    r = p.fetch_data()
    assert r.available
    assert r.data["status"] == "ALARM"
    assert r.data["name"] == "Gate"
