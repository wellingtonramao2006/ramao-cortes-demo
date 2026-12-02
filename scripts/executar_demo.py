"""Launch the app using only the separate fictional demo database."""

import os
import runpy
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DEMO_DATABASE = ROOT_DIR / "database" / "ramao_teste.db"


def main():
    if not DEMO_DATABASE.is_file():
        raise FileNotFoundError(
            "Banco de demonstração ausente. Crie-o primeiro com "
            "'python -m scripts.criar_banco_teste'."
        )
    os.environ["RAMAOCORTES_DB_PATH"] = str(DEMO_DATABASE)
    os.environ["RAMAOCORTES_DEMO_MODE"] = "1"
    runpy.run_module("app", run_name="__main__")


if __name__ == "__main__":
    main()
