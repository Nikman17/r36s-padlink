#!/usr/bin/env python3
"""Build the portable-port release zip and copy the Windows receiver."""

import hashlib
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist-release"

USER_FILES = ("settings.json", "profiles.json", "hardware.json", "app.log")


def read_version():
    text = (ROOT / "console" / "padlink" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', text, re.M)
    if not match:
        raise SystemExit("Cannot find __version__ in console/padlink/__init__.py")
    return match.group(1)


def checked_bytes(path):
    data = path.read_bytes()
    if path.suffix in (".sh", ".py") and b"\r\n" in data:
        raise SystemExit(f"CRLF line endings are not allowed in release payload: {path}")
    return data


def skip_file(path):
    return "__pycache__" in path.parts or path.suffix == ".pyc"


def release_files():
    """Yield (absolute source path, path relative to ports/, mode) for the port payload."""
    yield ROOT / "console" / "R36S Pad Link.sh", "R36S Pad Link.sh", 0o755
    yield ROOT / "console" / "padlink_main.py", "r36s-padlink/padlink_main.py", 0o644

    for src, arcbase in (
        (ROOT / "console" / "padlink", "r36s-padlink/padlink"),
        (ROOT / "common", "r36s-padlink/common"),
    ):
        for path in sorted(src.rglob("*")):
            if not path.is_file() or skip_file(path):
                continue
            arcname = arcbase + "/" + path.relative_to(src).as_posix()
            yield path, arcname, 0o644

    fonts = ROOT / "tools" / "fonts"
    for name in ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "OFL.txt"):
        yield fonts / name, "r36s-padlink/fonts/" + name, 0o644

    yield ROOT / "pc" / "index.html", "r36s-padlink/pc/index.html", 0o644
    yield ROOT / "pc" / "padlink_receiver.py", "r36s-padlink/pc/padlink_receiver.py", 0o644
    yield (
        ROOT / "common" / "padlink_protocol.py",
        "r36s-padlink/pc/padlink_protocol.py",
        0o644,
    )


def check_payload(entries):
    for rel, data in entries.items():
        name = rel.rsplit("/", 1)[-1]
        if rel.startswith("r36s-padlink/") and name.endswith(".sh"):
            raise SystemExit(
                f".sh files are not allowed inside r36s-padlink/ "
                f"(EmulationStation would show it as a game folder): {rel}"
            )
        if name in USER_FILES:
            raise SystemExit(
                f"user data files must not be part of the release payload: {rel}"
            )


def zip_writestr(zf, arcname, data, mode):
    info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o100000 | mode) << 16
    zf.writestr(info, data)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build(out_dir=OUT, exe_src=ROOT / "pc" / "PadLinkReceiver.exe"):
    version = read_version()
    exe_src = Path(exe_src)
    if not exe_src.is_file():
        raise SystemExit(
            "pc/PadLinkReceiver.exe is missing; "
            "build it with pc\\build_exe.bat or copy it from Releases"
        )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"R36S-PadLink-v{version}.zip"
    exe_out = out_dir / "PadLinkReceiver.exe"
    sums_path = out_dir / "SHA256SUMS.txt"
    ports_dir = out_dir / "ports"

    entries = {}
    modes = {}
    for path, rel, mode in release_files():
        entries[rel] = checked_bytes(path)
        modes[rel] = mode
    entries["r36s-padlink/pc/PadLinkReceiver.exe"] = exe_src.read_bytes()
    modes["r36s-padlink/pc/PadLinkReceiver.exe"] = 0o644
    check_payload(entries)

    with zipfile.ZipFile(zip_path, "w") as zf:
        for rel in sorted(entries):
            zip_writestr(zf, "ports/" + rel, entries[rel], modes[rel])

    if ports_dir.exists():
        shutil.rmtree(ports_dir)
    for rel, data in entries.items():
        target = ports_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    launcher = ports_dir / "R36S Pad Link.sh"
    launcher.chmod(0o755)

    shutil.copyfile(exe_src, exe_out)
    sums = []
    for path in (zip_path, exe_out):
        sums.append(f"{sha256(path)}  {path.name}")
    sums_path.write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")

    return zip_path, exe_out, sums_path


def main():
    zip_path, exe_out, sums_path = build()
    print(zip_path)
    print(exe_out)
    print(sums_path)


if __name__ == "__main__":
    main()
