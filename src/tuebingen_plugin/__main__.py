from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "tuebingen_plugin.server:create_app",
        factory=True,
        host="0.0.0.0",  # noqa: S104 - container listener
        port=int(os.environ.get("PORT", "8080")),
    )


if __name__ == "__main__":
    main()
