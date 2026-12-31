"""`make up` stops when something else holds a collector port.

The native Mac agent (deploy/mac-agent) listens on 4317, 4318 and 8888, the
same ports the collector publishes. With it running, `wait-healthy.sh` gets an
answer on 8888 from the agent and reports the collector healthy.

docker and lsof are stubbed so the result does not depend on what this machine
runs. The held port is real.
"""

import contextlib
import errno
import os
import socket
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PREFLIGHT = REPO_ROOT / "scripts" / "preflight.sh"
PORTS = (4317, 4318, 8888)


@contextlib.contextmanager
def held(port):
    """Listen on a loopback port, as the native agent does."""
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
            sock.listen()
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            # Something on this machine already holds it: the same condition.
            print(f"port {port} already held: {exc}")
        yield


def listening(port):
    with socket.socket() as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0


def stub(bin_dir, name, body):
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def run(tmp_path, command, *, collector_running=False, holder=""):
    """Run `command` with stubbed docker and lsof. Returns (result, docker calls)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "docker.log"
    calls.touch()
    ps_output = "abc123" if collector_running else ""
    stub(
        bin_dir,
        "docker",
        f'echo "$*" >> "{calls}"\ncase "$*" in *" ps "*) echo "{ps_output}" ;; esac',
    )
    stub(bin_dir, "lsof", f"printf 'p42\\nc{holder}\\n'" if holder else "exit 1")
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "GRAFANA_ADMIN_PASSWORD": "unit-test-only",  # pragma: allowlist secret
    }
    result = subprocess.run(
        command, cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=30
    )
    return result, calls.read_text()


@pytest.mark.unit
@pytest.mark.parametrize("target", ["up", "up-dora", "up-full"])
def test_make_up_stops_with_a_message_when_a_port_is_held(tmp_path, target):
    with held(8888):
        result, docker_calls = run(tmp_path, ["make", target])
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "8888" in output
    assert "launchctl unload" in output
    assert "launchctl load" in output
    assert " up -d" not in docker_calls, "compose started despite the held port"


@pytest.mark.unit
@pytest.mark.parametrize("port", PORTS)
def test_each_collector_port_is_checked(tmp_path, port):
    with held(port):
        result, _ = run(tmp_path, [str(PREFLIGHT), "ports"], holder="otelcol-c")
    assert result.returncode == 1, result.stdout + result.stderr
    assert f"{port} (held by otelcol-c)" in result.stdout


@pytest.mark.unit
def test_rerunning_on_a_running_stack_passes(tmp_path):
    """The collector's own published ports are not a clash."""
    with held(8888):
        result, _ = run(tmp_path, [str(PREFLIGHT), "ports"], collector_running=True)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.unit
def test_agent_is_reported_even_while_the_collector_runs(tmp_path):
    """With Docker in a VM the container can run while the agent keeps the port."""
    with held(8888):
        result, _ = run(
            tmp_path,
            [str(PREFLIGHT), "ports"],
            collector_running=True,
            holder="otelcol-c",
        )
    assert result.returncode == 1, result.stdout + result.stderr


@pytest.mark.unit
def test_agent_is_found_behind_another_listener(tmp_path):
    """lsof can list Docker's forwarder ahead of the agent on the same port."""
    with held(8888):
        result, _ = run(
            tmp_path,
            [str(PREFLIGHT), "ports"],
            collector_running=True,
            holder="com.docke\\np43\\ncotelcol-c",
        )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "held by otelcol-c" in result.stdout


@pytest.mark.unit
def test_free_ports_pass(tmp_path):
    busy = [p for p in PORTS if listening(p)]
    if busy:
        pytest.skip(f"ports already in use on this machine: {busy}")
    result, _ = run(tmp_path, [str(PREFLIGHT), "ports"])
    assert result.returncode == 0, result.stdout + result.stderr
