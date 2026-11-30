"""Compara las llamadas del frontend (js/api.js) con las rutas publicadas del API Gateway.
Uso: python validacion/contratos.py   -> imprime la tabla y deja docs/contratos_frontend_gateway.json"""

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
AUTH = {("POST", "/auth/login"): "A01", ("POST", "/auth/register"): "A02", ("GET", "/auth/me"): "A03",
        ("POST", "/auth/logout"): "A04"}


def rutas_gateway(texto: str) -> list[tuple]:
    sub = {"{ID}": r"([A-Za-z0-9_-]{1,40})", "{NUM}": r"([0-9]{1,9})"}
    rutas = []
    for rid, metodo, patron in re.findall(r'R\("(S\d+)", "(\w+)", f?"([^"]+)"', texto):
        for k, v in sub.items():
            patron = patron.replace(k, v)
        rutas.append((rid, metodo, re.compile(f"^/api/{patron}$")))
    return rutas


def llamadas_frontend(texto: str) -> list[dict]:
    salida = []
    for n, linea in enumerate(texto.splitlines(), 1):
        m = re.search(r'request\([`"](/(?:api|auth)/[^`"?]*)', linea)
        if not m:
            continue
        metodo = re.search(r'method: "(\w+)"', linea)
        ruta = re.sub(r"\$\{[^}]+\}", "1", m.group(1))
        ruta = re.sub(r"\$\{.*$", "", ruta).strip()  # parametros de consulta opcionales
        salida.append({"linea": n, "metodo": metodo.group(1) if metodo else "GET", "ruta_js": m.group(1), "ruta": ruta})
    return salida


def comparar(raiz: Path = RAIZ) -> list[dict]:
    rutas = rutas_gateway((raiz / "servicios/api-gateway/app.py").read_text(encoding="utf-8"))
    filas = []
    for ll in llamadas_frontend((raiz / "chocomania-frontend/js/api.js").read_text(encoding="utf-8")):
        destino = AUTH.get((ll["metodo"], ll["ruta"]))
        if not destino:
            destino = next((rid for rid, met, pat in rutas if met == ll["metodo"] and pat.match(ll["ruta"])), None)
        filas.append({**ll, "ruta_gateway": destino or "SIN RUTA", "coincide": destino is not None})
    return filas


if __name__ == "__main__":
    filas = comparar(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ)
    for f in filas:
        print(f"api.js:{f['linea']:<4} {f['metodo']:6} {f['ruta_js']:45} -> {f['ruta_gateway']}")
    (RAIZ / "docs").mkdir(exist_ok=True)
    (RAIZ / "docs/contratos_frontend_gateway.json").write_text(json.dumps(filas, ensure_ascii=False, indent=2), encoding="utf-8")
    malas = [f for f in filas if not f["coincide"]]
    print(f"{len(filas)} llamadas, {len(malas)} sin ruta en el Gateway")
    sys.exit(1 if malas else 0)
