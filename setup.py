"""Setuptools build hook bundling canonical references/*.json shards into zh_audit/_data/."""

from __future__ import annotations

from pathlib import Path
import shutil
from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPyWithShards(build_py):
    """Copy references/*.json into build_lib/zh_audit/_data/ so installed wheels are self-contained."""

    def run(self) -> None:
        super().run()
        root = Path(__file__).resolve().parent
        ref_dir = root / "references"
        target_dir = Path(self.build_lib) / "zh_audit" / "_data"
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "__init__.py").write_text("", encoding="utf-8")
        for shard_path in ref_dir.glob("*.json"):
            shutil.copy2(shard_path, target_dir / shard_path.name)


setup(cmdclass={"build_py": BuildPyWithShards})
