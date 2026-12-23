# WP1 · M1

From the repository root, run `python3 python/profiling/wp1.py` with Pandas installed. The script checks the 38 original files against the shared reference and regenerates the [investigation](../../docs/wp1/README.md) and both inventory CSVs. The [lineage](../../docs/wp1/lineage.md) describes the actual mappings. Review it whenever a loader or target changes.

Run `python3 -m unittest discover -s tests -p test_wp1.py` to verify the output. For an ad hoc profile of another directory use `python3 python/profiling/profile.py PATH`.
