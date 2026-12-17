"""Run a captured Python reproducer in a local, resource-limited sandbox."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4

from .files import ReviewError


ENVIRONMENTS = ("sp", "jax", "torch")
OUTPUT_LIMIT = 128 * 1024
ENV_PREFIX = "SIEVARY_ENV\t"
BOOTSTRAP = """
from importlib.metadata import PackageNotFoundError, version
from importlib.metadata import distribution as load_distribution
from importlib import import_module
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

distribution = sys.argv.pop(1)
verify_build = sys.argv.pop(1) == 'verify-build'
packages = {}
runtime = {}
if distribution:
    try:
        packages[distribution] = version(distribution)
    except PackageNotFoundError:
        pass
if distribution in {'numpy', 'scipy', 'pandas', 'torch', 'statsmodels'} or (distribution and verify_build):
    try:
        package = import_module(distribution)
        module_version = getattr(package, 'version', None)
        origin = Path(package.__file__).resolve()
        revision = (getattr(module_version, 'git_revision', None)
                    or getattr(package, '__git_version__', None)
                    or getattr(module_version, 'git_version', None))
        runtime = {'origin': str(origin), 'in_review_environment': origin.is_relative_to('/opt/env'),
                   'version': str(package.__version__), 'git_revision': revision}
    except Exception as exc:
        runtime = {'probe_error': str(exc)}
if verify_build and runtime.get('in_review_environment'):
    try:
        package_metadata = load_distribution(distribution)
        direct_url = json.loads(package_metadata.read_text('direct_url.json'))
        runtime['wheel_sha256'] = direct_url['archive_info']['hashes']['sha256']
        verified_origin = False
        for entry in package_metadata.files or ():
            file = entry.locate().resolve()
            if not file.is_relative_to('/opt/env'):
                raise ValueError('A distribution file lies outside the review environment')
            if file.name == 'RECORD' and file.parent.name.endswith('.dist-info'):
                runtime['installed_record_sha256'] = hashlib.sha256(file.read_bytes()).hexdigest()
            if entry.hash is not None:
                with file.open('rb') as stream:
                    digest = hashlib.file_digest(stream, entry.hash.mode).digest()
                encoded = base64.urlsafe_b64encode(digest).decode().rstrip('=')
                if encoded != entry.hash.value:
                    raise ValueError('An installed file disagrees with RECORD')
                verified_origin |= file == origin
        runtime['installed_files_verified'] = verified_origin
    except (OSError, ValueError, TypeError, KeyError) as exc:
        runtime['build_probe_error'] = str(exc)
print('SIEVARY_ENV\\t' + json.dumps({'python': platform.python_version(),
                                    'platform': platform.platform(),
                                    'packages': packages, 'runtime': runtime}), flush=True)
os.execv(sys.executable, [sys.executable, '-I', '-B', '-X', 'utf8', '/case/reproduce.py'])
"""


@dataclass(frozen=True)
class Replay:
    environment: dict | None
    stdout: str
    stderr: str
    returncode: int | None
    timed_out: bool
    stdout_sha256: str
    stderr_sha256: str


def run_reproducer(source, *, distribution, environment, review_root, timeout, verify_build=False):
    if not 1 <= timeout <= 600:
        raise ReviewError("Timeout must be between 1 and 600 seconds")
    if environment not in (*ENVIRONMENTS, "system"):
        raise ReviewError(f"Unknown replay environment: {environment}")
    if any(shutil.which(tool) is None for tool in ("bwrap", "systemd-run", "systemctl")):
        raise ReviewError("Local replay requires Bubblewrap and a systemd user manager")

    sandbox = [
        "bwrap", "--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent",
        "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib", "/lib64", "--proc", "/proc", "--dev", "/dev",
        "--size", "67108864", "--tmpfs", "/tmp", "--chdir", "/tmp",
        "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp",
        "--setenv", "OPENBLAS_NUM_THREADS", "1", "--setenv", "OMP_NUM_THREADS", "1",
        "--setenv", "MKL_NUM_THREADS", "1", "--setenv", "TZ", "UTC",
    ]
    python = "/usr/bin/python3"
    if environment != "system":
        venv = (review_root / environment).resolve()
        if not (venv / "bin/python").is_file() or not (venv / "pyvenv.cfg").is_file():
            raise ReviewError(f"Missing sc-review environment: {venv}")
        sandbox.extend(["--ro-bind", str(venv), "/opt/env"])
        python = "/opt/env/bin/python"

    unit = f"sievary-replay-{uuid4().hex}.service"
    launch = [
        "systemd-run", "--user", "--quiet", "--wait", "--pipe", "--collect",
        "--service-type=exec", "--unit", unit, "-p", "MemoryMax=1G",
        "-p", "MemorySwapMax=0", "-p", "TasksMax=64", "-p", "CPUQuota=200%",
        "-p", f"LimitFSIZE={OUTPUT_LIMIT}", "-p", "LimitCORE=0",
        "-p", f"RuntimeMaxSec={timeout}s", "-p", "TimeoutStopSec=2s",
    ]
    with TemporaryDirectory(prefix="sievary-replay-") as temporary:
        directory = Path(temporary)
        payload = directory / "reproduce.py"
        payload.write_bytes(source)
        sandbox.extend(["--ro-bind", str(payload), "/case/reproduce.py",
                        "--remount-ro", "/", "--", python, "-I", "-B", "-X", "utf8",
                        "-c", BOOTSTRAP, distribution, "verify-build" if verify_build else "runtime"])
        with (directory / "stdout").open("w+b") as out, (directory / "stderr").open("w+b") as err:
            timed_out = False
            try:
                result = subprocess.run(launch + sandbox, stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=err, timeout=timeout + 8,
                                        check=False)
                returncode = result.returncode
            except subprocess.TimeoutExpired:
                subprocess.run(["systemctl", "--user", "stop", unit],
                               capture_output=True, timeout=5, check=False)
                timed_out = True
                returncode = None
            out.seek(0)
            err.seek(0)
            stdout = out.read(OUTPUT_LIMIT)
            stderr = err.read(OUTPUT_LIMIT)

    metadata = None
    first_line, _, output = stdout.partition(b"\n")
    if first_line.startswith(ENV_PREFIX.encode()):
        metadata = json.loads(first_line.removeprefix(ENV_PREFIX.encode()))
        stdout = output
    return Replay(metadata, stdout.decode("utf-8", errors="replace"),
                  stderr.decode("utf-8", errors="replace"), returncode, timed_out,
                  hashlib.sha256(stdout).hexdigest(), hashlib.sha256(stderr).hexdigest())
