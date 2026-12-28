"""Release packaging, portable-port layout and launcher tests."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "console"))

import build_release  # noqa: E402

REQUIRED = [
    "ports/R36S Pad Link.sh",
    "ports/r36s-padlink/padlink_main.py",
    "ports/r36s-padlink/padlink/__init__.py",
    "ports/r36s-padlink/common/padlink_protocol.py",
    "ports/r36s-padlink/fonts/LiberationSans-Regular.ttf",
    "ports/r36s-padlink/pc/index.html",
    "ports/r36s-padlink/pc/padlink_receiver.py",
    "ports/r36s-padlink/pc/padlink_protocol.py",
    "ports/r36s-padlink/pc/PadLinkReceiver.exe",
]


def make_dummy_exe(directory):
    exe = os.path.join(directory, "PadLinkReceiver.exe")
    with open(exe, "wb") as handle:
        handle.write(b"MZdummy")
    return exe


def build_tmp(tmp):
    out = os.path.join(tmp, "out")
    os.makedirs(out, exist_ok=True)
    return build_release.build(out_dir=out, exe_src=make_dummy_exe(tmp))


class BuildReleaseTest(unittest.TestCase):
    def test_zip_layout_and_unpacked_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path, exe_out, sums_path = build_tmp(tmp)
            self.assertTrue(os.path.isfile(zip_path))
            self.assertTrue(os.path.isfile(exe_out))
            self.assertTrue(os.path.isfile(sums_path))

            with zipfile.ZipFile(zip_path) as zf:
                infos = zf.infolist()
                names = [i.filename for i in infos]
                for name in names:
                    self.assertTrue(name.startswith("ports/"), name)
                for required in REQUIRED:
                    self.assertIn(required, names)

                launcher = zf.getinfo("ports/R36S Pad Link.sh")
                self.assertEqual((launcher.external_attr >> 16) & 0o777, 0o755)

                for name in names:
                    rel = name[len("ports/"):]
                    base = name.rsplit("/", 1)[-1]
                    if rel.startswith("r36s-padlink/"):
                        self.assertFalse(name.endswith(".sh"), name)
                    self.assertNotIn(
                        base,
                        ("settings.json", "profiles.json", "hardware.json", "app.log"),
                        name,
                    )
                    self.assertNotIn("__pycache__", name)
                    self.assertFalse(name.endswith(".pyc"), name)
                    if name.endswith((".sh", ".py")):
                        self.assertNotIn(b"\r\n", zf.read(name), name)

                zip_set = set(names)

            ports_dir = os.path.join(tmp, "out", "ports")
            disk_set = set()
            for dirpath, _dirnames, filenames in os.walk(ports_dir):
                for filename in filenames:
                    full = os.path.join(dirpath, filename)
                    rel = os.path.relpath(full, ports_dir).replace(os.sep, "/")
                    disk_set.add("ports/" + rel)
            self.assertEqual(zip_set, disk_set)

    def test_missing_exe_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                build_release.build(
                    out_dir=os.path.join(tmp, "out"), exe_src=os.path.join(tmp, "none.exe")
                )


class HomeTest(unittest.TestCase):
    def test_home_env_override_and_default(self):
        import padlink_main

        old = os.environ.pop("PADLINK_HOME", None)
        try:
            self.assertEqual(
                os.path.normpath(padlink_main.home()),
                os.path.normpath(os.path.join(str(ROOT), "console")),
            )
            os.environ["PADLINK_HOME"] = "/some/where"
            self.assertEqual(padlink_main.home(), "/some/where")
        finally:
            if old is None:
                os.environ.pop("PADLINK_HOME", None)
            else:
                os.environ["PADLINK_HOME"] = old


def have_pygame():
    try:
        import pygame  # noqa: F401

        return True
    except Exception:
        return False


class FontPathTest(unittest.TestCase):
    def test_port_bundled_fonts(self):
        if not have_pygame():
            self.skipTest("pygame not installed")
        with tempfile.TemporaryDirectory() as tmp:
            build_tmp(tmp)
            staged = os.path.join(tmp, "out", "ports", "r36s-padlink")
            code = (
                "import sys; sys.path.insert(0, sys.argv[1]);"
                "from padlink.ui.theme import font_path;"
                "print(font_path())"
            )
            env = dict(os.environ)
            env.pop("PADLINK_FONT_DIR", None)
            env["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
            proc = subprocess.run(
                [sys.executable, "-c", code, staged],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            found = proc.stdout.strip().splitlines()[-1].strip()
            self.assertTrue(found, "font_path() returned nothing")
            expected = os.path.join(staged, "fonts")
            self.assertEqual(
                os.path.normpath(os.path.dirname(found)).lower(),
                os.path.normpath(expected).lower(),
                found,
            )


FAKE_PYTHON = """#!/bin/bash
if [ "$1" = "-c" ]; then
  [ -f "$FAKE_STATE/pygame" ] && exit 0
  exit 1
fi
echo "home=$PADLINK_HOME script=$1" >> "$FAKE_STATE/ran"
exit 0
"""

FAKE_APT = """#!/bin/bash
echo "$@" >> "$FAKE_STATE/apt"
case "$*" in
  *install*) : > "$FAKE_STATE/pygame" ;;
esac
exit 0
"""


def find_git_bash():
    candidates = [
        os.environ.get("PADLINK_TEST_BASH", ""),
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
    ]
    which = shutil.which("bash")
    if which and "system32" not in which.lower():
        candidates.append(which)
    for cand in candidates:
        if cand and os.path.isfile(cand):
            return cand
    return None


def cygpath(path):
    path = os.path.abspath(path).replace("\\", "/")
    if len(path) > 1 and path[1] == ":":
        path = "/" + path[0].lower() + path[2:]
    return path


def write_exec(path, content):
    with open(path, "w", newline="\n") as handle:
        handle.write(content)
    os.chmod(path, 0o755)


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.bash = find_git_bash()
        if not self.bash:
            self.skipTest("Git Bash not found")
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ports = os.path.join(self.tmp, "ports")
        self.appdir = os.path.join(self.ports, "r36s-padlink")
        self.state = os.path.join(self.tmp, "state")
        for d in (self.ports, self.appdir, self.state):
            os.makedirs(d, exist_ok=True)
        shutil.copyfile(
            str(ROOT / "console" / "R36S Pad Link.sh"),
            os.path.join(self.ports, "R36S Pad Link.sh"),
        )
        with open(os.path.join(self.appdir, "padlink_main.py"), "w") as handle:
            handle.write("# minimal stub\n")
        self.fakepy = os.path.join(self.tmp, "fakepy")
        write_exec(self.fakepy, FAKE_PYTHON)

    def base_env(self, extra=None):
        env = dict(os.environ)
        env.update(
            {
                "PADLINK_PYTHON": cygpath(self.fakepy),
                "PADLINK_ERROR_DELAY": "0",
                "FAKE_STATE": cygpath(self.state),
                "PADLINK_LEGACY_HOME": cygpath(os.path.join(self.tmp, "legacy-nonexistent")),
            }
        )
        if extra:
            env.update(extra)
        return env

    def run_launcher(self, extra_env=None):
        env = self.base_env(extra_env)
        return subprocess.run(
            [self.bash, cygpath(os.path.join(self.ports, "R36S Pad Link.sh"))],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )

    def read(self, path):
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()

    def ran_lines(self):
        ran = os.path.join(self.state, "ran")
        return self.read(ran) if os.path.isfile(ran) else ""

    def test_legacy_copy_and_run(self):
        legacy = os.path.join(self.tmp, "legacy")
        os.makedirs(legacy)
        with open(os.path.join(legacy, "settings.json"), "w") as handle:
            handle.write("{}")
        with open(os.path.join(legacy, "profiles.json"), "w") as handle:
            handle.write("legacy")
        own = os.path.join(self.appdir, "profiles.json")
        with open(own, "w") as handle:
            handle.write("own")
        # pygame present: the fake python's -c check needs the marker
        open(os.path.join(self.state, "pygame"), "w").close()

        extra = {
            "PADLINK_SUDO": "",
            "PADLINK_LEGACY_HOME": cygpath(legacy),
        }
        proc = self.run_launcher(extra)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        ran = self.ran_lines()
        self.assertIn("home=", ran)
        home_part = ran.split("home=", 1)[1].split(" ", 1)[0]
        self.assertTrue(home_part.rstrip("/").endswith("r36s-padlink"), ran)
        self.assertTrue(os.path.isfile(os.path.join(self.appdir, "settings.json")))
        self.assertEqual(self.read(own), "own")

    def test_apt_install_when_pygame_missing(self):
        bindir = os.path.join(self.tmp, "bin")
        os.makedirs(bindir)
        write_exec(os.path.join(bindir, "apt-get"), FAKE_APT)
        write_exec(os.path.join(bindir, "apt-get.exe"), FAKE_APT)
        env = {
            "PADLINK_SUDO": "env",
            "PATH": os.path.abspath(bindir) + os.pathsep + os.environ["PATH"],
        }
        proc = self.run_launcher(env)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        apt_log = self.read(os.path.join(self.state, "apt"))
        self.assertIn("install -y python3-pygame", apt_log)
        self.assertIn("home=", self.ran_lines())
        app_log = self.read(os.path.join(self.appdir, "app.log"))
        self.assertIn("installing python3-pygame", app_log)

    def test_no_pygame_no_sudo_fails(self):
        env = {"PADLINK_SUDO": ""}
        proc = self.run_launcher(env)
        self.assertEqual(proc.returncode, 1, proc.stderr + proc.stdout)
        self.assertEqual(self.ran_lines(), "")
        app_log = self.read(os.path.join(self.appdir, "app.log"))
        self.assertIn("sudo apt update && sudo apt install -y python3-pygame", app_log)

    def test_missing_appdir_fails(self):
        shutil.rmtree(self.appdir)
        proc = self.run_launcher()
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(
            os.path.isfile(os.path.join(self.ports, "r36s-padlink-error.log"))
        )


if __name__ == "__main__":
    unittest.main()
