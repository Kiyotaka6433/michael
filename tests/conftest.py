import os
import tempfile

# Offline tests: no model loading (quote windows ranked by word overlap only).
os.environ.setdefault("MICHAEL_SEMANTIC_WINDOWS", "0")

# Always a throwaway database and no vault, even when these are set in the shell: the tests write claims, jobs and an
# index, so running them against a real MICHAEL_DATA_DIR would overwrite it.
_real = os.environ.get("MICHAEL_DATA_DIR")
_tmp = tempfile.mkdtemp(prefix="michael-test-")
os.environ["MICHAEL_DATA_DIR"] = _tmp
os.environ["MICHAEL_NOTES_DIR"] = os.path.join(_tmp, "notes")
os.environ.pop("MICHAEL_VAULT", None)


def pytest_configure(config):
    """`pytest -m eval` only reads the labels and adds verifier scores to the cache, so it may use the real data
    directory: with the scores cached it takes about 11 minutes on a laptop CPU."""
    if config.option.markexpr == "eval" and _real:
        os.environ["MICHAEL_DATA_DIR"] = _real
