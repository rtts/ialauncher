import os
import re
import sys
import tomllib
from datetime import datetime

import msilib
from cabarchive import CabArchive, CabFile
from cx_Freeze import Executable, setup

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(root)
sys.path.insert(0, root)

with open("pyproject.toml", "rb") as f:
    project = tomllib.load(f)["project"]
with open("ialauncher/__init__.py", encoding="utf-8") as f:
    version = re.search(r'^__version__ = "(.+)"$', f.read(), re.MULTILINE).group(1)


def create_cabinet(filename, files):
    """Create a compressed cabinet, because Wine's FCICreate doesn't compress."""
    cabinet = CabArchive()
    for path, name in files:
        mtime = datetime.fromtimestamp(os.path.getmtime(path))
        with open(path, "rb") as f:
            cabinet[name] = CabFile(f.read(), mtime=mtime)
    with open(filename, "wb") as f:
        f.write(cabinet.save(compress=True, sort=False))


msilib.FCICreate = create_cabinet

setup(
    name="IA Launcher",
    version=version,
    description=project["description"],
    author="Return to the Source",
    author_email=project["authors"][0]["email"],
    url=project["urls"]["Homepage"],
    options={
        "build_exe": {
            "packages": ["ialauncher", "games"],
            "excludes": ["pygame.docs"],
            "include_msvcr": True,
            "include_files": [("LICENSE", "LICENSE.txt")],
            "replace_paths": [("*", ""), (root, "")],
        },
        "bdist_msi": {
            "product_name": "IA Launcher",
            "output_name": f"ialauncher-{version}-amd64.msi",
            "upgrade_code": "{5CFBACDE-7A56-4C59-879B-A5B263B5D68A}",
            "all_users": False,
            "install_icon": "windows/ia.ico",
            "directories": [
                ("ProgramMenuFolder", "TARGETDIR", "."),
                ("DesktopFolder", "TARGETDIR", "."),
            ],
            "data": {
                "Shortcut": [
                    (
                        "S_DESKTOP",
                        "DesktopFolder",
                        "IA Launcher",
                        "TARGETDIR",
                        "[TARGETDIR]ialauncher.exe",
                        None,
                        None,
                        None,
                        None,
                        None,
                        None,
                        "TARGETDIR",
                    )
                ],
            },
        },
    },
    executables=[
        Executable(
            "windows/main.py",
            target_name="ialauncher.exe",
            base="gui",
            shortcut_name="IA Launcher",
            shortcut_dir="ProgramMenuFolder",
            icon="windows/ia.ico",
        )
    ],
)
