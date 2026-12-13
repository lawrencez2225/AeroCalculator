"""PyInstaller entry point. Dispatch frozen workers before loading Qt."""
import multiprocessing
import os
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    from aerocalc.launch import main
    raise SystemExit(main())
