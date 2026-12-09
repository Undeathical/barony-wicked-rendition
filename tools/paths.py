"""Where things are. Override with environment variables (install.sh sets them)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEAM = os.path.expanduser(os.environ.get("STEAM_DIR", "~/.local/share/Steam"))
GAME = os.path.expanduser(os.environ.get("BARONY_DIR", os.path.join(STEAM, "steamapps/common/Barony")))
WORKSHOP = os.path.expanduser(os.environ.get("BARONY_WORKSHOP_DIR", os.path.join(STEAM, "steamapps/workshop/content/371970")))
WR_ID = "1828792406"
WR = os.path.join(WORKSHOP, WR_ID)
USER_DIR = os.path.expanduser(os.environ.get("BARONY_WR_USER_DIR", "~/.barony-wr"))  # the game's own user folder
