"""Entry point for the standalone desktop bundle."""

import sys

from robot_arm_studio.__main__ import main

if __name__ == "__main__":
    if sys.argv[1:] == ["--check-install"]:
        # Exercise the frozen imports without relying on the runner's display or GPU.
        from robot_arm_studio.ui.main_window import MainWindow
    else:
        raise SystemExit(main())
