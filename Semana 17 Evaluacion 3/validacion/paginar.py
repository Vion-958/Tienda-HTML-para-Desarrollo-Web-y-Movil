"""Genera el informe en dos pasadas para escribir los numeros de pagina de los indices.
Uso: python validacion/paginar.py  (necesita node, LibreOffice y pdftotext)"""

import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"
SOFFICE = Path("/root/.claude/skills/synced")  # se busca soffice.py del skill o soffice en el PATH


def romano(n: int) -> str:
    valores = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    salida = ""
    for v, s in valores:
        while n >= v:
            salida, n = salida + s, n - v
    return salida


def a_pdf(docx: Path) -> Path:
    envoltura = next(SOFFICE.rglob("docx/scripts/office/soffice.py"), None)
    cmd = [sys.executable, str(envoltura)] if envoltura else ["soffice"]
    subprocess.run(cmd + ["--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
                   check=True, capture_output=True)
    return docx.with_suffix(".pdf")


def paginas_pdf(pdf: Path) -> list[list[str]]:
    texto = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, text=True).stdout
    return [[" ".join(l.split()) for l in pag.splitlines() if l.strip()] for pag in texto.split("\f")]


def calcular(paginas: list[list[str]], indice: dict) -> dict:
    primera = lambda i: paginas[i][0] if paginas[i] else ""  # noqa: E731
    inicio = next(i for i in range(len(paginas)) if primera(i).startswith("1. INTRODUCCI"))
    salida = {"ÍNDICE DE CONTENIDOS": romano(1)}
    for t in ("ÍNDICE DE FIGURAS", "ÍNDICE DE TABLAS"):
        i = next(i for i in range(1, inicio) if primera(i) == t)
        salida[t] = romano(i)
    for t in indice["contenido"]:
        corto = t[:30]
        i = next((i for i in range(inicio, len(paginas)) if any(l.startswith(corto) for l in paginas[i])), None)
        salida[t] = str(i - inicio + 1) if i is not None else "?"
    for t in indice["figuras"] + indice["tablas"]:
        rotulo = t.split(" “")[0] + " “"
        i = next((i for i in range(inicio, len(paginas)) if any(l.startswith(rotulo) for l in paginas[i])), None)
        salida[t] = str(i - inicio + 1) if i is not None else "?"
    return salida


def main():
    mapa = DOCS / ".paginas_informe.json"
    anterior = None
    for pasada in range(4):
        subprocess.run(["node", str(RAIZ / "validacion/informe.js"), str(mapa)], check=True, capture_output=True)
        pdf = a_pdf(DOCS / "INFORME_EVALUACION_3.docx")
        indice = json.loads((DOCS / ".indice_informe.json").read_text(encoding="utf-8"))
        nuevo = calcular(paginas_pdf(pdf), indice)
        mapa.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1), encoding="utf-8")
        faltan = [k for k, v in nuevo.items() if v == "?"]
        print(f"pasada {pasada + 1}: {len(nuevo)} entradas, sin pagina: {faltan[:5]}")
        if nuevo == anterior:
            break
        anterior = nuevo
    print("Informe:", DOCS / "INFORME_EVALUACION_3.docx", "y", pdf)


if __name__ == "__main__":
    main()
