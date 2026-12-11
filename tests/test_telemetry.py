"""Telemetry is optional and off by default (README → Telemetry): the plugin
and the examples start the servers with no wrapper and no OTEL_ variable, the
OpenTelemetry SDK is a dependency group and never a runtime dependency, and
the group holds no instrumentation package, so no web request to a tracker
becomes a span or gains a trace header."""

import json
import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROJECT = tomllib.loads((REPO / "pyproject.toml").read_text())
README = (REPO / "README.md").read_text()


def names(requirements):
    return {re.split(r"[<>=!~ \[;]", r, maxsplit=1)[0].lower() for r in requirements}


def test_the_plugin_starts_every_server_without_telemetry():
    manifest = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text())
    for name, server in manifest["mcpServers"].items():
        text = json.dumps(server)
        assert "OTEL_" not in text, name
        assert "opentelemetry" not in text, name
        assert "otel" not in server["args"], name


def test_the_examples_start_no_server_with_telemetry():
    """A comment may say how to turn it on; no line that runs does."""
    for path in sorted((REPO / "examples").rglob("*")):
        if path.suffix not in {".yaml", ".yml", ".py", ".json", ".toml"}:
            continue
        for line in path.read_text().splitlines():
            code = line.split("#", 1)[0]
            assert "OTEL_" not in code and "opentelemetry" not in code, f"{path.name}: {line.strip()}"


def test_the_sdk_is_a_group_and_not_a_runtime_dependency():
    runtime = names(PROJECT["project"]["dependencies"])
    assert not {n for n in runtime if n.startswith("opentelemetry")}
    group = names(PROJECT["dependency-groups"]["otel"])
    assert {"opentelemetry-distro", "opentelemetry-exporter-otlp-proto-http"} <= group
    for other, requirements in PROJECT["dependency-groups"].items():
        if other != "otel":
            assert not {n for n in names(requirements) if n.startswith("opentelemetry")}, other


def test_the_group_instruments_no_library():
    group = names(PROJECT["dependency-groups"]["otel"])
    assert not {n for n in group if n.startswith("opentelemetry-instrumentation")}
    lock = tomllib.loads((REPO / "uv.lock").read_text())
    locked = {p["name"] for p in lock["package"]}
    assert not {n for n in locked if n.startswith("opentelemetry-instrumentation-")}


def test_the_readme_s_command_and_variables_keep_stdout_for_the_protocol():
    section = README.split("## Telemetry (optional)", 1)[1].split("\n## ", 1)[0]
    assert "uv run --group otel opentelemetry-instrument python -m server" in section
    for line in ("OTEL_TRACES_EXPORTER=otlp", "OTEL_METRICS_EXPORTER=none", "OTEL_LOGS_EXPORTER=none",
                 "OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf"):
        assert line in section, line
    assert not re.search(r"OTEL_\w+_EXPORTER=console", README)
