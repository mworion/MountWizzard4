# MountWizzard4 - Python-based tool for interacting with 10micron mounts
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2019-2026 mworion
import time
from fabric import Connection
from invoke import task

#
# defining all necessary virtual client login for building over all platforms
#

client = {
    "ubuntu26": {
        "user": "mw@astro-ubuntu26.uranus",
        "work": "/home/mw/test",
        "scp": "mw@astro-ubuntu26.uranus:/home/mw/test",
    },
    "astrocomp": {
        "user": "mw@astro-comp.uranus",
        "work": "/home/mw/test",
        "scp": "mw@astro-comp.uranus:/home/mw/test",
    },
    "win11": {
        "user": "mw@astro-win11.uranus",
        "work": "c:\\Users\\mw\\test",
        "scp": "mw@astro-win11.uranus:/Users/mw/test",
    },
    "mac26": {
        "user": "mw@astro-mac26.uranus",
        "work": "/Users/mw/test",
        "scp": "mw@astro-mac26.uranus:/Users/mw/test",
    },
}


def runMW(c, param):
    c.run(param)


def printMW(param):
    print(param)


@task
def log(c):
    runMW(c, "python3 logViewer.py")


@task
def clean_mw(c):
    printMW("clean mountwizzard")
    runMW(c, "rm -rf .pytest_cache")
    runMW(c, "rm -rf mw4.egg-info")
    runMW(c, 'find ./src/mw4 | grep -E "(__pycache__)" | xargs rm -rf')
    runMW(c, 'find ./tests | grep -E "(__pycache__)" | xargs rm -rf')
    printMW("clean mountwizzard finished\n")


@task
def update_builtins(c):
    printMW("updating builtins")
    runMW(c, "cp ./work/data/de440_mw4.bsp ./src/mw4/assets/data/de440_mw4.bsp")
    runMW(c, "cp ./work/data/finals2000A.all ./src/mw4/assets/data/finals2000A.all")
    runMW(c, "cp ./work/data/finals.data ./src/mw4/assets/data/finals.data")
    runMW(c, "cp ./work/data/CDFLeapSeconds.txt ./src/mw4/assets/data/CDFLeapSeconds.txt")
    printMW("updating builtins finished\n")


@task
def build_widgets(c):
    printMW("building widgets")
    widgetDirIn = "./src_add/widgets/"
    widgetDirOut = "./src/mw4/gui/widgets/"
    widgets = [
        "analyse",
        "devicePopup",
        "downloadPopup",
        "hemisphere",
        "image",
        "keypad",
        "main",
        "measure",
        "message",
        "satelliteHor",
        "satelliteMap",
        "simulator",
        "setting",
        "video",
        "uploadPopup",
        "material",
    ]
    for widget in widgets:
        nameIn = widgetDirIn + widget
        nameOut = widgetDirOut + widget
        runMW(c, f"uv run pyside6-uic {nameIn}.ui > {nameOut}_ui.py")
    printMW("building widgets finished\n")


@task(pre=[build_widgets, update_builtins])
def build(c):
    printMW("building dist mountwizzard4")
    runMW(c, "rm -f dist/*.tar.gz")
    runMW(c, "rm -f dist/*.whl")
    runMW(c, "uv build")
    runMW(
        c,
        "cp dist/mountwizzard4*.tar.gz ../MountWizzard4/dist/mountwizzard4.tar.gz",
    )
    printMW("building dist mountwizzard4 finished\n")


@task(pre=[build])
def build_test(c):
    printMW("build mountwizzard4")
    runMW(c, "rm -f dist/*.tar.gz")
    runMW(c, "uv build")
    runMW(
        c,
        "cp dist/mountwizzard4*.tar.gz ../MountWizzard4/dist/mountwizzard4.tar.gz",
    )
    printMW("build-test mountwizzard4 finished\n")


@task(pre=[build])
def publish(c):
    printMW("publishing mountwizzard4")
    runMW(c, "rm -f dist/*.tar.gz")
    runMW(c, "uvx uv-publish")
    printMW("publishing mountwizzard4 finished\n")


@task()
def test(c):
    printMW("testing mountwizzard4")
    runMW(c, "ruff format src tests")
    runMW(c, "ruff check src tests")
    runMW(c, "uv run pyrefly check")
    runMW(c, "lint-imports")
    runMW(c, "pytest tests/unit_tests")
    printMW("testing mountwizzard finished\n")


@task(pre=[])
def pypiCleanup(c):
    printMW("...clean pypi from alpha versions")
    regex = "1\\.\\w*\\.\\d\\D\\d*$"
    runMW(c, f"pypi-cleanup -u mworion -p mountwizzard4 -r {regex} -y")


def test_windows(c, user, work, scp):
    conn = Connection(host=client["win11"]["user"])
    ps_script = """
        Remove-Item -Path C:\\Users\\mw\\test -Recurse -Force -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Path C:\\Users\\mw\\test
    """
    result = conn.run(f'powershell -Command "{ps_script}"', hide=False)
    printMW(result)

    with c.cd("dist"):
        printMW("...copy *.tar.gz to test dir")
        runMW(c, f"scp -r mountwizzard4.tar.gz {scp}")

    conn = Connection(host=client["win11"]["user"])
    ps_script = """
        Set-Item -Path env:UV_PYTHON_INSTALL_DIR -Value 'C:\\uv-python'
        Set-Location C:\\Users\\mw\\test
        uv venv -p 3.14-x86_64
        uv pip install mountwizzard4.tar.gz
        Start-ScheduledTask -TaskName 'MW4'
    """
    result = conn.run(f'powershell -Command "{ps_script}"', hide=False)
    printMW(result)
    runMW(c, f'ssh {user} "schtasks /run /tn "MW4""')


def remoteLinuxTest(c, key):
    entry = client[key]
    user = entry["user"]
    work = entry["work"]
    scp = entry["scp"]
    printMW("...delete test dir")
    runMW(c, f'ssh {user} "rm -rf {work}"')
    time.sleep(1)
    printMW("...make test dir")
    runMW(c, f'ssh {user} "mkdir {work}"')
    time.sleep(1)

    with c.cd("dist"):
        printMW("...copy *.tar.gz to test dir")
        runMW(c, f"scp -r mountwizzard4.tar.gz {scp}")

    runMW(c, f'ssh {user} "cd {work} && ~/.local/bin/uv venv -p 3.13"')
    runMW(c, f'ssh {user} "cd {work} && ~/.local/bin/uv pip install mountwizzard4.tar.gz"')
    if "ubuntu" in key:
        userName = user.split("@")[0]
        guiEnv = f"XAUTHORITY=/home/{userName}/.Xauthority DISPLAY=:0 "
        runMW(
            c,
            f'ssh {user} "cd {work} && {guiEnv}~/.local/bin/uv run mw4 -t 1"',
        )
    else:
        runMW(c, f'ssh {user} "cd {work} && ~/.local/bin/uv run mw4 -t 1"')


@task
def test_win11(c):
    printMW("test win11 install")
    entry = client["win11"]
    test_windows(c, entry["user"], entry["work"], entry["scp"])
    printMW("test win11 install finished\n")


@task
def test_ubuntu26(c):
    printMW("test ubuntu26 install")
    remoteLinuxTest(c, "ubuntu26")
    printMW("test ubuntu26 install finished\n")


@task
def test_astrocomp(c):
    printMW("test astrocomp install")
    remoteLinuxTest(c, "astrocomp")
    printMW("test astrocomp install finished\n")


@task
def test_mac26(c):
    printMW("test mac26 install")
    remoteLinuxTest(c, "mac26")
    printMW("test mac26 install finished\n")
