"""Docker inventory and an opt-in one-GPU visibility check."""

import json
import subprocess
from pathlib import Path


def images() -> dict[str, str]:
    path = Path(__file__).resolve().parents[1] / "configs" / "images.json"
    refs = json.loads(path.read_text(encoding="utf-8"))
    expected = {"cuda", "nurec", "nurec_tools", "isaac"}
    if not isinstance(refs, dict) or set(refs) != expected:
        raise ValueError(f"expected image roles: {sorted(expected)}")
    for role, ref in refs.items():
        if (not isinstance(ref, str) or not ref.startswith("nvcr.io/nvidia/")
                or any(c.isspace() for c in ref)
                or ":" not in ref.split("/")[-1]
                or ref.rsplit(":", 1)[-1] in ("", "latest")):
            raise ValueError(f"{role}: use a versioned NVIDIA image reference")
    return refs


def docker(*args: str) -> str:
    result = subprocess.run(["docker", *args], text=True, capture_output=True,
                            timeout=45, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"docker exited {result.returncode}")
    return result.stdout.strip()


def inventory(refs: dict[str, str], gpu: int | None = None) -> dict:
    if gpu is not None and gpu < 0:
        raise ValueError("GPU index must be non-negative")
    report = {"images": {}, "errors": {}}
    for role, ref in refs.items():
        try:
            item, = json.loads(docker("image", "inspect", ref))
            cfg = item.get("Config") or {}
            report["images"][role] = {
                "reference": ref, "id": item["Id"], "digests": item.get("RepoDigests") or [],
                "entrypoint": cfg.get("Entrypoint"), "cmd": cfg.get("Cmd"),
                "user": cfg.get("User"), "workdir": cfg.get("WorkingDir"),
            }
        except (RuntimeError, ValueError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
            report["errors"][role] = str(exc)
    if gpu is not None and "cuda" in report["images"]:
        try:
            # Run the inspected local image by ID. No pull, volumes or host network.
            result = docker("run", "--rm", "--pull=never", "--network=none",
                            "--gpus", f"device={gpu}", "--entrypoint", "nvidia-smi",
                            report["images"]["cuda"]["id"],
                            "--query-gpu=uuid,name,driver_version,memory.total",
                            "--format=csv,noheader")
            if len(result.splitlines()) != 1 or not result.startswith("GPU-"):
                raise RuntimeError(f"expected exactly one visible GPU, got {result!r}")
            report["gpu"] = {"host_index": gpu, "nvidia_smi": result}
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
            report["errors"]["gpu"] = str(exc)
    return report
