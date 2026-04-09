"""Packaging entry point for the public-safe simulator demo."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import zipfile
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
PACKAGE_ROOT = REPO_ROOT / "package"
SERVER_DIR = REPO_ROOT / "server"
LAUNCHER_DIR = REPO_ROOT / "gui" / "launcher"
MOCK_DIR = REPO_ROOT / "mock-server"
DOCS_DIR = REPO_ROOT / "docs"
DIST_DIR = PACKAGE_ROOT / "dist"
WORK_DIR = PACKAGE_ROOT / ".work"

EXCLUDES = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".DS_Store",
}


def ensure_dirs() -> None:
    for path in (PACKAGE_ROOT, DIST_DIR, WORK_DIR):
        path.mkdir(parents=True, exist_ok=True)


def run(cmd: list[str], cwd: Path) -> None:
    print("[RUN]", " ".join(cmd), f"(cwd={cwd})")
    result = subprocess.run(cmd, cwd=str(cwd), check=False)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def newest_jar() -> Path:
    jars = sorted((SERVER_DIR / "build" / "libs").glob("realtime-message-simulator-server-*.jar"))
    if not jars:
        raise SystemExit("[ERROR] built jar not found. Run `jar` or `all` first.")
    return jars[-1]


def build_server_jar() -> Path:
    ensure_dirs()
    gradlew = "./gradlew" if (SERVER_DIR / "gradlew").exists() else "gradle"
    run([gradlew, "clean", "bootJar"], SERVER_DIR)
    jar_path = newest_jar()
    target = DIST_DIR / jar_path.name
    shutil.copy2(jar_path, target)
    print(f"[INFO] copied jar to {target}")
    return target


def copy_tree_filtered(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        if any(part in EXCLUDES for part in rel.parts):
            continue
        target = dst / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def zip_dir(src_dir: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in src_dir.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(src_dir))


def bundle_source(include_jar: bool = False) -> Path:
    ensure_dirs()
    bundle_root = WORK_DIR / "bundle-source"
    if bundle_root.exists():
        shutil.rmtree(bundle_root)
    bundle_root.mkdir(parents=True, exist_ok=True)

    copy_tree_filtered(LAUNCHER_DIR, bundle_root / "gui" / "launcher")
    copy_tree_filtered(MOCK_DIR, bundle_root / "mock-server")
    copy_tree_filtered(DOCS_DIR, bundle_root / "docs")

    if include_jar:
        jar_path = newest_jar()
        runtime_dir = bundle_root / "runtime"
        runtime_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(jar_path, runtime_dir / jar_path.name)

    (bundle_root / "README.txt").write_text(
        "\n".join(
            [
                "Realtime Message Simulator Demo Bundle",
                "",
                "Contents:",
                "- gui/launcher : tkinter launcher",
                "- mock-server  : local mock API",
                "- docs         : architecture notes",
                "- runtime      : built server jar (optional)",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    zip_path = DIST_DIR / "realtime-message-simulator-demo-bundle.zip"
    zip_dir(bundle_root, zip_path)
    print(f"[INFO] bundle created at {zip_path}")
    return zip_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Package the public-safe simulator demo")
    parser.add_argument(
        "target",
        choices=("jar", "bundle", "all"),
        nargs="?",
        default="all",
        help="artifact to build",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.target == "jar":
        build_server_jar()
        return
    if args.target == "bundle":
        bundle_source(include_jar=True)
        return
    build_server_jar()
    bundle_source(include_jar=True)


if __name__ == "__main__":
    main()
