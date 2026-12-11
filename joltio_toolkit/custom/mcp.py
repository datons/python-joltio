"""Compatibilidad de `joltio mcp`: el servidor vive en la CLI nativa compartida."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from joltio.config import read_api_key
from joltio_toolkit.config import effective_workspace, load_session, session_path
from joltio_toolkit.http import CliError


def native_cli() -> str:
    """Busca un binario nativo; nunca vuelve a ejecutar el wrapper Python homónimo."""
    explicit = os.environ.get("JOLTIO_NATIVE_CLI")
    candidates = [Path(explicit).expanduser().resolve()] if explicit else [
        Path(directory) / ("joltio.exe" if os.name == "nt" else "joltio")
        for directory in [str(Path.home() / ".local" / "bin"), *os.get_exec_path()]
    ]
    for candidate in candidates:
        try:
            with candidate.open("rb") as source:
                magic = source.read(4)
            if not (magic.startswith((b"\x7fELF", b"MZ")) or magic in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce", b"\xca\xfe\xba\xbe")):
                continue
            result = subprocess.run([str(candidate), "--version"], capture_output=True, text=True, timeout=10, check=True)
            release = json.loads(result.stdout)
            if release.get("name") == "joltio" and tuple(map(int, release["version"].split("."))) >= (0, 6, 0):
                return str(candidate)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            continue
    raise CliError("MCP usa la CLI nativa de Joltio 0.6.0 o posterior. Instálala desde https://joltio.app/cli; si conviven ambas CLI, define JOLTIO_NATIVE_CLI con su ruta.")


def mcp() -> None:
    """Arranca el mismo registro y transporte stdio que la CLI, con la sesión actual."""
    executable = native_cli()
    session = load_session()
    environment = dict(os.environ)
    environment["JOLTIO_SESSION"] = str(session_path())
    environment["JOLTIO_URL"] = session.base_url
    environment["JOLTIO_API_URL"] = session.api_url
    if session.admin_api_url:
        environment["JOLTIO_ADMIN_API_URL"] = session.admin_api_url
    key = environment.get("JOLTIO_API_KEY") or environment.get("JOLTIO_DATA_API_KEY") or environment.get("DATONS_API_KEY") or read_api_key()
    if key and not environment.get("JOLTIO_TOKEN"):
        environment["JOLTIO_API_KEY"] = key
    workspace = effective_workspace()
    args = [executable, *( ["--workspace", workspace] if workspace else []), "mcp"]
    os.execve(executable, args, environment)
