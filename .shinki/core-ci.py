#!/usr/bin/env python3
"""Build the native Artemis adapter and produce the CoreKit Cargo receipt."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
TARGET = "x86_64-pc-windows-msvc"
PACKAGE = "shinki-emu-art3m1s-core"


def windows_environment():
    env = os.environ.copy()
    if env.get("VSCMD_ARG_TGT_ARCH") != "x64":
        vswhere = Path(env["PROGRAMFILES(X86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        install = subprocess.check_output(
            [str(vswhere), "-latest", "-products", "*", "-requires",
             "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
            text=True,
        ).strip()
        if not install:
            raise RuntimeError("Visual Studio with x64 C++ build tools is required")
        vcvars = Path(install) / "VC/Auxiliary/Build/vcvars64.bat"
        shell = env["COMSPEC"]
        settings = subprocess.check_output(
            f'"{shell}" /d /s /c ""{vcvars}" >nul && set"',
            executable=shell,
            text=True,
        )
        for line in settings.splitlines():
            if "=" in line and not line.startswith("="):
                key, value = line.split("=", 1)
                env[key.upper()] = value
    redist = env["VCTOOLSREDISTDIR"]
    if not Path(redist, "x64").is_dir():
        raise RuntimeError("MSVC x64 redistributables are required for the native closure")
    llvm = Path(env.setdefault("LIBCLANG_PATH", str(Path(env["PROGRAMFILES"]) / "LLVM/bin")))
    if not (llvm / "libclang.dll").is_file():
        raise RuntimeError(f"libclang.dll missing from {llvm}")
    for tool in ("git", "cl", "cmake", "ninja"):
        if not shutil.which(tool, path=env["PATH"]):
            raise RuntimeError(f"{tool} is not on the MSVC build PATH")
    if "GITHUB_ENV" in env:
        with Path(env["GITHUB_ENV"]).open("a", encoding="utf-8") as github_env:
            print(f"VCToolsRedistDir={redist}", file=github_env)
    return env


def test_dll_dirs(messages):
    """Take the test loader path from FFmpeg's own native build report."""
    dirs = set()
    for line in messages.open(encoding="utf-8"):
        message = json.loads(line)
        if message["reason"] != "build-script-executed":
            continue
        path = Path(message["out_dir"]) / "native-inputs.json"
        if not path.is_file():
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        if any(asset["dest"] == "licenses/ffmpeg/copyright" for asset in report["licenses"]):
            dirs.update(str(Path(dll).parent) for dll in report["runtime"] if Path(dll).is_file())
    if len(dirs) != 1:
        raise RuntimeError("expected a single pinned FFmpeg runtime directory in Cargo's native inputs")
    return dirs.pop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=[TARGET])
    parser.add_argument("--mode", required=True, choices=["standalone"])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error(f"{args.target} requires a Windows x64 MSVC runner")

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    messages = out / "cargo.jsonl"
    partial = out / "cargo.jsonl.partial"
    messages.unlink(missing_ok=True)
    env = windows_environment()
    scratch = Path(env.get("RUNNER_TEMP", str(out.parent))) / "artemis"
    if env.get("RUNNER_ENVIRONMENT") == "github-hosted":
        # SPIRV-Tools produces deeply nested MSVC object paths.
        scratch = Path(scratch.anchor) / "art"
    env.setdefault("CARGO_TARGET_DIR", str(scratch / "target"))
    env.setdefault("SHINKI_EMU_WORK_ROOT", str(scratch / "native"))
    flags = ["--locked", "--release", "-p", PACKAGE, "--target", args.target, "--no-default-features"]

    with partial.open("wb") as stream:
        build = subprocess.run(
            ["cargo", "build", *flags, "--lib", "--message-format=json"],
            cwd=ROOT, env=env, stdout=stream,
        )
    if build.returncode:
        for line in partial.read_text(encoding="utf-8").splitlines():
            if text := json.loads(line).get("message", {}).get("rendered"):
                print(text, file=sys.stderr, end="")
        build.check_returncode()

    env["PATH"] = test_dll_dirs(partial) + os.pathsep + env["PATH"]
    subprocess.run(
        ["cargo", "test", *flags, "--lib", "--",
         "session::tests::timeline_reset_retires_old_context_and_accepts_new_window_request", "--exact"],
        cwd=ROOT, env=env, check=True,
    )
    subprocess.run(["cargo", "test", *flags, "--test", "lifecycle"], cwd=ROOT, env=env, check=True)
    partial.replace(messages)


if __name__ == "__main__":
    main()
