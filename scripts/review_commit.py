#!/usr/bin/env python3
"""Envia um commit (ou intervalo BASE..HEAD) para o agente revisor no Langflow."""
import os
import subprocess
import sys

import requests

LANGFLOW_URL = os.environ.get("LANGFLOW_URL", "http://localhost:7860")
FLOW_ID = os.environ["LANGFLOW_FLOW_ID"]
API_KEY = os.environ["LANGFLOW_API_KEY"]
MAX_CHARS = int(os.environ.get("REVIEW_MAX_CHARS", "60000"))


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True, errors="replace")


def collect(ref: str) -> tuple[str, str, str, str]:
    """Retorna (id_da_sessao, metadados, resumo_de_arquivos, diff)."""
    if ".." in ref:  # intervalo, ex.: origin/main..HEAD
        base, head = ref.split("..", 1)
        meta = git("log", "--format=%h | %an | %s%n%b", f"{base}..{head}")
        stat = git("diff", "--stat", f"{base}...{head}")
        diff = git("diff", "-U5", f"{base}...{head}")
        session = git("rev-parse", head).strip()
    else:  # commit único
        meta = git("show", "-s", "--format=Commit: %H%nAutor: %an%nData: %ad%nMensagem:%n%B", ref)
        stat = git("show", "--stat", "--format=", ref)
        diff = git("show", "--format=", "-U5", ref)
        session = git("rev-parse", ref).strip()
    return session, meta, stat, diff


def main() -> None:
    ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    session, meta, stat, diff = collect(ref)

    aviso = ""
    if len(diff) > MAX_CHARS:
        diff = diff[:MAX_CHARS]
        aviso = f"\n\n[AVISO: diff truncado em {MAX_CHARS} caracteres. Revisão parcial.]"

    texto = (
        f"## Metadados\n{meta}\n\n"
        f"## Arquivos alterados\n{stat}\n\n"
        f"## Diff\n```diff\n{diff}\n```{aviso}"
    )

    resp = requests.post(
        f"{LANGFLOW_URL}/api/v1/run/{FLOW_ID}",
        headers={"x-api-key": API_KEY},
        json={
            "input_value": texto,
            "input_type": "chat",
            "output_type": "chat",
            "session_id": session,  # evita que um commit "lembre" do anterior
        },
        timeout=300,
    )
    resp.raise_for_status()
    data = resp.json()

    try:
        print(data["outputs"][0]["outputs"][0]["results"]["message"]["text"])
    except (KeyError, IndexError, TypeError):
        print("Formato de resposta inesperado:\n", data)
        sys.exit(1)


if __name__ == "__main__":
    main()