# Releasing

Once, on <https://pypi.org/manage/account/publishing/>, add a *pending publisher* with exactly these values:

| Field | Value |
|---|---|
| PyPI Project Name | `backedby` |
| Owner | `Kiyotaka6433` |
| Repository name | `backedby` |
| Workflow name | `release-backedby.yml` |
| Environment name | `pypi` |

For each release:

1. Set the new version in `pyproject.toml`, `src/backedby/__init__.py` and `server.json` (twice), and commit.
2. `git tag backedby-v0.1.0` and `git push origin backedby-v0.1.0`. The workflow builds the package and publishes it.
3. For the MCP registry, in this folder: `mcp-publisher login github`, then `mcp-publisher publish`.
