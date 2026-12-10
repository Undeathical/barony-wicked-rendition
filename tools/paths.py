"""Where things are. Override with environment variables (install.sh sets them)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.name == "nt":   # Windows: install.ps1 passes BARONY_DIR etc.; these are only the fallbacks
    _DEFAULT_STEAM = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Steam")
    _DEFAULT_USER = os.path.join(os.environ.get("APPDATA", "~"), "barony-wr")
else:
    _DEFAULT_STEAM = "~/.local/share/Steam"
    _DEFAULT_USER = "~/.barony-wr"
STEAM = os.path.expanduser(os.environ.get("STEAM_DIR", _DEFAULT_STEAM))
GAME = os.path.expanduser(os.environ.get("BARONY_DIR", os.path.join(STEAM, "steamapps/common/Barony")))
WORKSHOP = os.path.expanduser(os.environ.get("BARONY_WORKSHOP_DIR", os.path.join(STEAM, "steamapps/workshop/content/371970")))
WR_ID = "1828792406"
WR = os.path.join(WORKSHOP, WR_ID)
USER_DIR = os.path.expanduser(os.environ.get("BARONY_WR_USER_DIR", _DEFAULT_USER))  # the game's own user folder
