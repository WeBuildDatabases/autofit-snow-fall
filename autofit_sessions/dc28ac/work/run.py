"""Run one Autofit experiment."""

import runpy
import sys

sys.argv = ["worker.py", *sys.argv[1:]]
runpy.run_path('/root/.local/share/uv/tools/autofit/lib/python3.13/site-packages/autofit/core/worker.py', run_name="__main__")
