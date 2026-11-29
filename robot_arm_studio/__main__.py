"""Launch the Robot Arm Studio desktop app."""


def main() -> int:
    try:
        from .ui.main_window import run
    except ModuleNotFoundError as error:
        if error.name not in {"PySide6", "pyvista", "pyvistaqt"}:
            raise
        raise SystemExit(
            "Cài phụ thuộc giao diện với python -m pip install '.[desktop]'"
        ) from error
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
