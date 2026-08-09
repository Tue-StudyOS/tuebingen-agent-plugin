# Contributing

Contributions are welcome. Keep changes narrow, typed, tested, and within the read-only v0.1 boundary.

## Development

Use Python 3.13 and `uv`:

```bash
uv sync --extra dev
uv run pytest
uv run ruff format --check .
uv run ruff check .
uv run mypy src
```

Write the failing test before changing behavior. Use synthetic upstream fixtures only; never commit real Alma pages, cookies, credentials, tokens, documents, signed URLs, or personally identifying records. Keep modules under the 300-line soft limit and prefer small protocol-based adapters.

Use conventional commit names such as `feat(alma): ...`, `fix(auth): ...`, and `docs: ...`. Pull requests should describe the boundary tested and distinguish synthetic verification from live university-service validation.
