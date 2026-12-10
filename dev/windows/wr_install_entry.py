"""Entry point of wr-convert.exe (PyInstaller, one file) and of `python wr_install_entry.py` for development.

install.sh runs exactly one Python program: `python3 -I tools/convert.py <out_dir>`. This does the same, on the
tools/ folder that sits next to the program (the tools are NOT frozen into the exe: they are read from disk, so
they stay byte-identical to the repo's and can be updated without rebuilding the exe).

  wr-convert.exe --help
  wr-convert.exe --version
  wr-convert.exe selftest          checks the tools run on this machine; needs no game files
  wr-convert.exe convert <out_dir> same as `python3 -I tools/convert.py <out_dir>`; reads BARONY_DIR,
                                   BARONY_WORKSHOP_DIR and BARONY_WR_USER_DIR from the environment (tools/paths.py)

The folder holding tools/ and patches/ is WR_PKG_DIR if set, else the exe's own folder, else (running as a plain
script from the repo) the repo root.
"""
import os
import runpy
import sys

# The tools' standard-library imports, spelled out so PyInstaller's analysis bundles them (the tools themselves
# are loaded from disk at run time, which the analysis cannot see).
import colorsys  # noqa: F401
import json  # noqa: F401
import re  # noqa: F401
import shutil  # noqa: F401
import struct  # noqa: F401
import subprocess  # noqa: F401
import tempfile  # noqa: F401
import zlib  # noqa: F401

VERSION = "wr-convert 1"


def pkg_dir():
    env = os.environ.get("WR_PKG_DIR")
    if env:
        return os.path.abspath(env)
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def usage():
    print(__doc__.strip())


def check_layout(root):
    for rel in ("tools/convert.py", "tools/paths.py", "patches/json_deltas.json"):
        if not os.path.isfile(os.path.join(root, rel)):
            sys.exit(f"ERROR: {rel} not found under {root}. Keep wr-convert.exe together with the tools/ and "
                     f"patches/ folders of the package, or set WR_PKG_DIR.")


def convert(root, args):
    if len(args) != 1:
        sys.exit("usage: wr-convert.exe convert <out_dir>")
    check_layout(root)
    from_env = {k: os.environ.get(k) for k in ("BARONY_DIR", "BARONY_WORKSHOP_DIR", "BARONY_WR_USER_DIR")}
    for k, v in from_env.items():
        if not v:
            sys.exit(f"ERROR: {k} is not set (install.ps1 sets it; set it yourself when running this by hand).")
    wr = os.path.join(from_env["BARONY_WORKSHOP_DIR"], "1828792406")
    if not os.path.isdir(os.path.join(from_env["BARONY_DIR"], "maps")):
        sys.exit(f"ERROR: {from_env['BARONY_DIR']} does not look like a Barony folder (no maps/ inside).")
    if not os.path.isdir(os.path.join(wr, "maps")):
        sys.exit(f"ERROR: the Wicked Rendition Workshop item is not at {wr} (no maps/ inside).")
    tools = os.path.join(root, "tools")
    sys.path.insert(0, tools)
    sys.argv = [os.path.join(tools, "convert.py"), args[0]]
    # same as `python3 -I tools/convert.py <out>`: __main__ semantics, __file__ = the real tools/convert.py
    runpy.run_path(sys.argv[0], run_name="__main__")


def selftest(root):
    """Everything that does not need Barony's or WR's files: imports, tables, PNG and JSON helpers, paths."""
    check_layout(root)
    import tempfile as tf
    tools = os.path.join(root, "tools")
    sys.path.insert(0, tools)
    os.environ.setdefault("BARONY_DIR", os.path.join(root, "no-barony"))
    os.environ.setdefault("BARONY_WORKSHOP_DIR", os.path.join(root, "no-workshop"))
    os.environ.setdefault("BARONY_WR_USER_DIR", os.path.join(root, "no-user"))
    import paths, jsondelta, lmp, wrmaps, pngtint  # noqa: F401,E401
    import convert  # imports everything convert.py needs; reads tools/*.json only
    assert paths.ROOT == os.path.abspath(root), (paths.ROOT, root)
    base = {"a": {"b": 1, "c": [1, 2]}, "d": "x"}
    mod = {"a": {"b": 2, "c": [1, 2]}, "d": "x", "e": 5}
    delta = jsondelta.json_delta(base, mod)
    assert delta == {"a": {"b": 2}, "e": 5}, delta
    jsondelta.json_apply(base, delta)
    assert base == mod
    px = [(10 * i, 200 - i, 5 * i, 255) for i in range(16)]
    with tf.TemporaryDirectory() as d:
        p = os.path.join(d, "t.png")
        pngtint.write_png(p, 4, 4, px)
        w, h, back = pngtint.read_png(p)
        assert (w, h) == (4, 4) and len(back) == 16
    assert convert.STAGE1.match("lastmine01.lmp") and not convert.STAGE1.match("start.lmp")
    assert len(convert.V5_TYPES) > 100
    deltas = json.load(open(os.path.join(root, "patches", "json_deltas.json"), encoding="utf-8"))
    names = open(os.path.join(root, "patches", "wr_copies.txt"), encoding="utf-8").read().split()
    print(f"selftest ok: python {sys.version.split()[0]}, {len(deltas)} json deltas, {len(names)} copied files, "
          f"{len(convert.V5_TYPES)} entity types, tools in {tools}")


def main(argv):
    sys.dont_write_bytecode = True   # never write __pycache__ next to the tools
    for stream in (sys.stdout, sys.stderr):   # file names may not fit the console code page
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if not argv or argv[0] in ("-h", "--help", "help"):
        usage()
        return 0
    if argv[0] == "--version":
        print(VERSION)
        return 0
    root = pkg_dir()
    if argv[0] == "selftest":
        selftest(root)
        return 0
    if argv[0] == "convert":
        convert(root, argv[1:])
        return 0
    print(f"unknown command {argv[0]!r}\n", file=sys.stderr)
    usage()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
