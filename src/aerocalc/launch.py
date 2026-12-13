"""Start the application after child process dispatch and cache isolation."""
from __future__ import annotations

from pathlib import Path
import os
import sys
import traceback

from .core import setup_environment


def main():
    if "--self-test" in sys.argv:
        os.environ["AEROCALCULATOR_TEST_OFFLINE"]="1"
    root=setup_environment()
    def hook(kind,value,tb):
        with (root/"desktop.log").open("a",encoding="utf-8") as f:
            traceback.print_exception(kind,value,tb,file=f)
        if sys.stderr is not None:
            traceback.print_exception(kind,value,tb)
    sys.excepthook=hook
    if "--self-test" in sys.argv:
        from .smoke import run
        return run(Path(sys.argv[sys.argv.index("--self-test")+1]))
    from .app import application, MainWindow
    app=application()
    window=MainWindow()
    window.show()
    return app.exec()
