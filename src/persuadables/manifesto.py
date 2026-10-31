import hashlib
import json
import subprocess
from importlib.metadata import version
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
PACOTES_REGISTRADOS = ("lightgbm", "scikit-uplift")


def _git(*argumentos: str) -> str | None:
    try:
        saida = subprocess.run(
            ["git", *argumentos], cwd=RAIZ, capture_output=True, text=True, check=True
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return saida.stdout.strip()


def hash_do_perfil(perfil: pd.DataFrame) -> str:
    linhas = pd.util.hash_pandas_object(perfil, index=False)
    return hashlib.sha256(linhas.to_numpy().tobytes()).hexdigest()


def montar(perfil: pd.DataFrame, hiperparametros: dict, semente: int) -> dict:
    alteracoes = _git("status", "--porcelain")
    return {
        "codigo_sha": _git("rev-parse", "HEAD"),
        "alteracoes_nao_commitadas": None if alteracoes is None else bool(alteracoes),
        "versoes": {pacote: version(pacote) for pacote in PACOTES_REGISTRADOS},
        "hiperparametros": hiperparametros,
        "semente": semente,
        "linhas_do_perfil": len(perfil),
        "perfil_sha256": hash_do_perfil(perfil),
    }


def gravar(destino: Path, manifesto: dict) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
