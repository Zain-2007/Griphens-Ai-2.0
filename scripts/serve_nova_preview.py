"""Run the browser audit with an isolated account database and the v2 embedding cache."""
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import uvicorn

from license_sahulat.api import create_app
from license_sahulat.dataset import ROOT


def main():
    runtime = ROOT / ".runtime"
    with tempfile.TemporaryDirectory(prefix="nova-browser-", dir=runtime) as directory:
        preview = Path(directory)
        source = runtime / "embeddings.sqlite"
        if source.is_file():
            with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
                with closing(sqlite3.connect(preview / "embeddings.sqlite")) as target:
                    original.backup(target)
        app = create_app(runtime=preview, initial=ROOT / "license_kb_v2.csv",
                         build_path=ROOT / "frontend" / "dist-nova")
        uvicorn.run(app, host="127.0.0.1", port=8502, access_log=False)


if __name__ == "__main__":
    main()
