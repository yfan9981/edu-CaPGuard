"""Shared project root and pinned-worker preflight for current experiment entry points."""
from pathlib import Path
import subprocess
import uuid

from cap_agents.execution import container_command

ROOT = Path(__file__).resolve().parents[1]


def preflight_docker(*, image: str | None = None) -> None:
    """Check the selected containment image without credentials or model calls."""
    program = ('print("sandbox_ready")' if image is None else
               'import numpy, pandas, shapely; print("sandbox_ready")')
    name = 'capguard-preflight-' + uuid.uuid4().hex
    command = container_command(name, program, image=image) if image is not None else container_command(name, program)
    result = subprocess.run(command, input=b'', capture_output=True, timeout=30)
    if result.returncode != 0 or result.stdout.strip() != b'sandbox_ready':
        raise RuntimeError('Pinned Docker sandbox preflight failed')
