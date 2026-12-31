"""Build and test an unsigned Windows x64 bundle on a prepared RustDesk host.

Requires the Windows x64 prerequisites in .github/workflows/flutter-build.yml,
including its Flutter patches, vcpkg dependencies and generated bridge files
from .github/workflows/bridge.yml. No publication or signing is performed.
"""
import hashlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "flutter/build/windows/x64/runner/Release"


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("A Windows x64 host with Visual Studio C++ tools is required.")
    if sys.argv[1:] == ["--package-only"]:
        package()
        return
    flutter = shutil.which("flutter")
    if not flutter or not shutil.which("cargo") or not os.environ.get("VCPKG_ROOT"):
        raise SystemExit("Configure Flutter, Cargo and VCPKG_ROOT first.")
    for path in ("src/bridge_generated.rs", "flutter/lib/generated_bridge.dart",
                 "flutter/lib/generated_bridge.freezed.dart"):
        if not (ROOT / path).is_file():
            raise SystemExit(f"Generate the Flutter Rust bridge first. Missing {path}")
    subprocess.run([flutter, "pub", "get", "--enforce-lockfile"],
                   cwd=ROOT / "flutter", check=True)
    args = [sys.executable, "build.py", "--portable", "--flutter",
            "--skip-portable-pack", "--hwcodec", "--vram"]
    subprocess.run(args, cwd=ROOT, check=True)
    features = subprocess.check_output(args + ["--print-features"], cwd=ROOT,
                                       text=True).strip()
    subprocess.run(["cargo", "test", "--locked", "--release", "--lib",
                    "--features", features], cwd=ROOT, check=True)
    subprocess.run(["cargo", "test", "--locked", "--release", "-p", "base"],
                   cwd=ROOT, check=True)
    package()


def package():
    for name in ("rustdesk.exe", "librustdesk.dll", "flutter_windows.dll",
                 "dylib_virtual_display.dll"):
        with (OUT / name).open("rb") as binary:
            header = binary.read(64)
            binary.seek(int.from_bytes(header[60:64], "little"))
            if header[:2] != b"MZ" or binary.read(6) != b"PE\0\0\x64\x86":
                raise SystemExit(f"Invalid Windows binary: {name}")
    if not (OUT / "data/flutter_assets/assets/qostereze.svg").is_file():
        raise SystemExit("Missing QosTereze logo in Flutter bundle.")
    # The Flutter runner needs its adjacent DLLs and data directory.
    archive = shutil.make_archive(str(OUT.parent / "QosTereze-x64"), "zip", OUT)
    digest = hashlib.sha256(Path(archive).read_bytes()).hexdigest()
    print(archive, digest)
    if os.getenv("GITHUB_ACTIONS"):
        print(f"::notice::QosTereze-x64.zip SHA256 {digest}")


if __name__ == "__main__":
    main()
