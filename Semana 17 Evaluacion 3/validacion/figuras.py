"""Recortes de capturas para el informe. La evidencia original completa queda en evidencias/<RUN>/.
Uso: python validacion/figuras.py  -> docs/figuras/*.jpg y docs/figuras/figuras.json"""

import json
import shutil
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
EVID = RAIZ / "evidencias"
SALIDA = RAIZ / "docs" / "figuras"

# (evidencia, titulo, alto maximo del recorte en pixeles de la captura)
FIGURAS = [
    ("RUN01-E028", "Cat\u00e1logo con inventory detenido en v3.0: muestra productos del respaldo local (INC01)", 900),
    ("RUN04-E028", "Cat\u00e1logo con inventory detenido en v3.1: informa que no est\u00e1 disponible", 900),
    ("RUN01-E022", "Mensaje tras perder la respuesta del pedido en v3.0 (antes del reintento que duplica, INC02)", 900),
    ("RUN04-E022", "Mensaje tras perder la respuesta del pedido en v3.1: reintentar no duplica", 900),
    ("RUN04-E002", "Pasarela sandbox con el monto del pedido (P01)", 700),
    ("RUN04-E003", "Mis pedidos con el pedido pagado (P01)", 1100),
    ("RUN04-E055", "Mis pedidos con payments detenido: aviso de datos incompletos (P10)", 1100),
    ("RUN01-E193", "Mi cuenta en m\u00f3vil, v3.0: la p\u00e1gina es m\u00e1s ancha que la pantalla (INC05)", 2400),
    ("RUN04-E215", "Mi cuenta en m\u00f3vil, v3.1: la tabla se desplaza dentro de su panel", 2400),
]


def buscar(eid: str) -> Path:
    run = eid.split("-")[0]
    for e in json.loads((EVID / run / "evidencias.json").read_text(encoding="utf-8")):
        if e["id"] == eid:
            return EVID / run / e["archivo"]
    raise KeyError(eid)


def main():
    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    SALIDA.mkdir(parents=True)
    lista = []
    for eid, titulo, alto in FIGURAS:
        img = Image.open(buscar(eid)).convert("RGB")
        recorte = img.crop((0, 0, img.width, min(img.height, alto)))
        destino = SALIDA / f"{eid}.jpg"
        recorte.thumbnail((1400, 1400))
        recorte.save(destino, quality=85)
        lista.append({"evidencia": eid, "titulo": titulo, "archivo": f"docs/figuras/{destino.name}",
                      "recortada": img.height > alto, "ancho": recorte.width, "alto": recorte.height})
    (SALIDA / "figuras.json").write_text(json.dumps(lista, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(lista), "figuras")


if __name__ == "__main__":
    main()
