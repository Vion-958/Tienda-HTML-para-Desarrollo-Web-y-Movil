"""Ejecuta el protocolo de la Evaluacion 3 desde el frontend y guarda evidencias numeradas.

Docker (E2):  python validacion/ejecutar.py --entorno docker --run RUN05 --version v3.1
Local (E1):   python validacion/ejecutar.py --entorno local --postgres postgresql://postgres@127.0.0.1:5433/postgres --run RUN03 --version v3.1
Cada ejecucion parte de un estado inicial controlado: bases recreadas con los datos de prueba."""

import argparse
import getpass
import platform
import sys
import time
import traceback
from pathlib import Path

import httpx

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from casos import CASOS  # noqa: E402
from entorno import Bloqueo, EntornoDocker, EntornoLocal, commit, guardar_json, huella  # noqa: E402
from evidencias import Ejecucion, Fallo, Prueba, ahora  # noqa: E402
from protocolo import PROTOCOLO_VERSION, prueba  # noqa: E402

CLAVE_PRUEBA = "Valida2026x"


def dispositivos(p) -> dict:
    movil = dict(p.devices["Pixel 7"])
    movil.pop("default_browser_type", None)
    return {
        "escritorio": {"opciones": {"viewport": {"width": 1366, "height": 768}}, "descripcion": "Escritorio 1366\u00d7768"},
        "movil": {"opciones": movil, "descripcion": f"M\u00f3vil emulado Pixel 7 ({movil['viewport']['width']}\u00d7"
                                                    f"{movil['viewport']['height']}, DPR {movil['device_scale_factor']}, t\u00e1ctil)"},
    }


def crear_usuario(gateway: str, nombre: str, comuna: str) -> dict:
    """Usuario de prueba con perfil, creado por la API publica (registro y perfil)."""
    with httpx.Client(base_url=gateway, timeout=15) as c:
        for intento in range(8):
            r = c.post("/auth/register", json={"username": nombre, "password": CLAVE_PRUEBA})
            if r.status_code != 429:
                break
            time.sleep(int(r.headers.get("retry-after", "10")) + 1)
        if r.status_code != 201:
            raise Bloqueo(f"no se pudo crear el usuario de prueba {nombre}: {r.status_code}")
        uid = r.json()["user_id"]
        r = c.put("/api/clients/me", json={"nombre": f"Cliente {nombre}", "email": f"{nombre}@example.com",
                                           "telefono": "+56922223333", "direccion": "Av. Prueba 100", "comuna": comuna})
        if r.status_code != 200:
            raise Bloqueo(f"no se pudo crear el perfil de {nombre}: {r.status_code}")
    return {"username": nombre, "clave": CLAVE_PRUEBA, "user_id": uid}


def resumen(res: dict) -> str:
    malas = [v for v in res["verificaciones"] if not v["ok"]]
    if res["estado"] == "aprobada":
        return f"Se cumplieron las {len(res['verificaciones'])} verificaciones."
    if malas:
        return "; ".join(f"{v['criterio']}: esperado {v['esperado']}, observado {v['observado']}" for v in malas)
    return res.get("motivo", "")


def main():
    ap = argparse.ArgumentParser(description="Validaci\u00f3n de recorridos cr\u00edticos con evidencias")
    ap.add_argument("--entorno", choices=["local", "docker"], required=True)
    ap.add_argument("--run", required=True, help="ID de la ejecuci\u00f3n, por ejemplo RUN05")
    ap.add_argument("--version", required=True, help="versi\u00f3n declarada, por ejemplo v3.1")
    ap.add_argument("--commit", default="", help="commit evaluado si no se detecta con git")
    ap.add_argument("--codigo", default=str(AQUI.parent), help="carpeta del c\u00f3digo evaluado")
    ap.add_argument("--postgres", default="", help="URL de administrador de PostgreSQL (solo entorno local)")
    ap.add_argument("--pruebas", default=",".join(CASOS), help="lista separada por comas")
    ap.add_argument("--viewports", default="escritorio,movil")
    ap.add_argument("--salida", default=str(AQUI.parent / "evidencias"))
    ap.add_argument("--ejecutor", default="", help="qui\u00e9n lanza la ejecuci\u00f3n")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    codigo = Path(args.codigo).resolve()
    carpeta = Path(args.salida) / args.run
    if carpeta.exists() and any(carpeta.iterdir()):
        sys.exit(f"{carpeta} ya existe: usa otro --run para no mezclar ejecuciones")
    entorno = (EntornoDocker(codigo) if args.entorno == "docker"
               else EntornoLocal(codigo, args.postgres, carpeta / "_logs_servicios"))
    pruebas = [x.strip() for x in args.pruebas.split(",") if x.strip()]
    print(f"{args.run}: preparando el entorno {entorno.nombre} (estado inicial controlado)...")
    entorno.iniciar()
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            perfiles = dispositivos(pw)
            contexto = {
                "run": args.run, "version": args.version, "huella_codigo": huella(codigo),
                "commit": args.commit or commit(codigo), "protocolo": PROTOCOLO_VERSION,
                "inicio": ahora(), "zona_horaria": "America/Santiago",
                "ejecutor": args.ejecutor or f"validacion/ejecutar.py (automatizado), lanzado por {getpass.getuser()}",
                "navegador": f"Chromium {navegador.version} (Playwright)", "maquina": platform.node(),
                "viewports": {k: v["descripcion"] for k, v in perfiles.items() if k in args.viewports.split(",")},
                **entorno.descripcion(),
            }
            ej = Ejecucion(args.run, carpeta, contexto)
            for vp in [v for v in args.viewports.split(",") if v]:
                sufijo = args.run.lower().replace("run", "r") + vp[0]
                try:
                    datos = {"cliente": crear_usuario(entorno.gateway, f"{sufijo}cli", "Providencia"),
                             "perfil": crear_usuario(entorno.gateway, f"{sufijo}per", "Santiago"),
                             "otro": crear_usuario(entorno.gateway, f"{sufijo}otr", "Macul"),
                             "ana": {"username": "ana", "clave": "1234", "user_id": "USR-001"}}
                except Bloqueo as e:
                    datos, error_datos = None, str(e)
                for pid in pruebas:
                    ficha = prueba(pid)
                    ctx = navegador.new_context(**perfiles[vp]["opciones"])
                    pagina = ctx.new_page()
                    pagina.on("dialog", lambda dlg: dlg.accept())
                    p = Prueba(ej, entorno, ficha, vp, pagina, perfiles[vp])
                    motivo = ""
                    try:
                        if datos is None:
                            raise Bloqueo(error_datos)
                        CASOS[pid](p, datos)
                        estado = "aprobada" if all(v["ok"] for v in p.verificaciones) else "fallida"
                    except Fallo:
                        estado = "fallida"
                    except Bloqueo as e:
                        estado, motivo = "bloqueada", f"Entorno: {e}"
                    except Exception as e:
                        estado, motivo = "bloqueada", f"Error del script de prueba: {type(e).__name__}: {str(e)[:200]}"
                        p.notas.append(traceback.format_exc()[-1500:])
                    try:
                        p.captura("Estado final de la pantalla")
                    except Exception:
                        pass
                    ctx.close()
                    res = p.cerrar(estado, "")
                    res["motivo"] = motivo
                    res["observado"] = resumen(res)
                    guardar_json(p.carpeta / "resultado.json", res)
                    print(f"  {pid} {vp:10} {estado.upper():10} {res['observado'][:110]}")
            navegador.close()
            ej.contexto["fin"] = ahora()
            ej.guardar()
    finally:
        entorno.cerrar()
    estados = [r["estado"] for r in ej.resultados]
    print(f"{args.run} terminado: " + ", ".join(f"{e} {estados.count(e)}" for e in ("aprobada", "fallida", "bloqueada")))
    print(f"Evidencias en {carpeta}")


if __name__ == "__main__":
    main()
