"""Run from the repository root with python3 -m av_sim."""

import argparse
import json
import sys
from pathlib import Path

from .adapters import BINDINGS
from .runtime import images, inventory
from .workflows import plan


def main() -> int:
    parser = argparse.ArgumentParser(description="av_sim 设计检查工具")
    commands = parser.add_subparsers(dest="command", required=True)
    preview = commands.add_parser("plan", help="打印实验计划，不运行容器")
    preview.add_argument("experiment", type=Path)
    doctor = commands.add_parser("doctor", help="检查本机 Docker 镜像，默认不启动容器")
    doctor.add_argument("--gpu", type=int, metavar="N", help="另用 CUDA 镜像检查单卡可见性")
    args = parser.parse_args()
    try:
        refs = images()
        if args.command == "doctor":
            report = inventory(refs, args.gpu)
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return int(bool(report["errors"]))
        spec = json.loads(args.experiment.read_text(encoding="utf-8"))
        steps = plan(spec)
        print(f"PLAN ONLY | {spec['workflow']} | 未启动容器或读取实验数据")
        for name, value in spec["inputs"].items():
            print(f"  {name} = {value}")
        for i, step in enumerate(steps, 1):
            binding = BINDINGS[step.operation]
            image = refs[binding.role] if binding.role else "独立适配 / 未绑定镜像"
            print(f"\n{i:02} {step.name} · {binding.tool} [{image}]")
            print(f"   {', '.join(step.inputs)} → {', '.join(step.outputs)}")
            print(f"   验收  {step.check}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
