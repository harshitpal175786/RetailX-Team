"""Standalone Pandas profiling entry point."""

import runpy

if __name__ == "__main__":
    runpy.run_module("profile_inputs", run_name="__main__")
