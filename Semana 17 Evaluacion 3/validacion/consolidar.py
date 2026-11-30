"""Consolida ejecuciones, regresion, incidencias y protocolo.
Genera docs/matriz_trazabilidad.xlsx y docs/informe_datos.json. Uso: python validacion/consolidar.py"""

import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import contratos  # noqa: E402
import protocolo as P  # noqa: E402
import registro_proceso as RP  # noqa: E402

RAIZ = AQUI.parent
EVID = RAIZ / "evidencias"
DOCS = RAIZ / "docs"
FINAL = "v3.1"
BASE = "v3.0"


def cargar_runs() -> list[dict]:
    runs = []
    for d in sorted(EVID.glob("RUN*")):
        if not (d / "ejecucion.json").exists():
            continue
        j = json.loads((d / "ejecucion.json").read_text(encoding="utf-8"))
        j["evidencias"] = json.loads((d / "evidencias.json").read_text(encoding="utf-8"))
        runs.append(j)
    return runs


def cargar_regs() -> list[dict]:
    regs = []
    for d in sorted(EVID.glob("REG*")):
        if not (d / "junit.xml").exists():
            continue
        ctx = json.loads((d / "contexto.json").read_text(encoding="utf-8"))
        casos = []
        for tc in ET.parse(d / "junit.xml").getroot().iter("testcase"):
            estado = "aprobada"
            if tc.find("failure") is not None or tc.find("error") is not None:
                estado = "fallida"
            elif tc.find("skipped") is not None:
                estado = "omitida"
            casos.append({"nombre": tc.get("name"), "modulo": tc.get("classname"), "estado": estado})
        regs.append({"id": d.name, **ctx, "casos": casos,
                     **{k: sum(c["estado"] == k for c in casos) for k in ("aprobada", "fallida", "omitida")}})
    return regs


def consolidar_pruebas(runs: list[dict], version: str) -> dict:
    """Aplica la regla de consolidacion a cada prueba distinta de una version."""
    estados = defaultdict(list)
    for r in runs:
        if r["contexto"]["version"] != version:
            continue
        for res in r["resultados"]:
            estados[res["prueba"]].append((r["contexto"]["run"], res["viewport"], res["estado"]))
    salida = {}
    for f in P.PRUEBAS:
        e = estados.get(f["id"], [])
        vals = {x[2] for x in e}
        if not e:
            final = "no ejecutada"
        elif "fallida" in vals:
            final = "fallida"
        elif vals == {"aprobada"}:
            final = "aprobada"
        else:
            final = "bloqueada"  # alguna ejecucion no pudo completarse: no respalda logro
        # Intermitente: el mismo viewport cambia de resultado entre ejecuciones de la misma version.
        por_vp = defaultdict(set)
        for _, vp, est in e:
            por_vp[vp].add(est)
        intermitente = any({"aprobada", "fallida"} <= x for x in por_vp.values())
        salida[f["id"]] = {"estado": final, "intermitente": intermitente, "detalle": e,
                           "runs": sorted({x[0] for x in e})}
    return salida


def regresion_ok(regs: list[dict], version: str, nombres: str) -> tuple[bool, list[str]]:
    casos = [c for r in regs if r["version"] == version for c in r["casos"]]
    faltan, malas = [], []
    for n in [x.strip() for x in nombres.split(",") if x.strip()]:
        propios = [c for c in casos if c["nombre"].startswith(n)]
        if not propios:
            faltan.append(n)
        elif any(c["estado"] == "fallida" for c in propios):
            malas.append(n)
    return not faltan and not malas, faltan + malas


def evaluar_requisitos(cons: dict, regs: list[dict], version: str) -> list[dict]:
    salida = []
    for r in P.REQUISITOS:
        pruebas = [x.strip() for x in r["pruebas"].split(",") if x.strip() and x.strip() != "\u2014"]
        estados = {p: cons[p]["estado"] for p in pruebas}
        reg_ok, reg_mal = regresion_ok(regs, version, r["regresion"])
        if pruebas and all(e == "aprobada" for e in estados.values()) and reg_ok:
            resultado = "Demostrado en el entorno evaluado"
        elif any(e == "aprobada" for e in estados.values()) and not any(e == "fallida" for e in estados.values()):
            resultado = "Parcialmente demostrado"
        elif any(e == "fallida" for e in estados.values()):
            resultado = "No demostrado"
        else:
            resultado = "No demostrado"
        pendientes = [p for p, e in estados.items() if e != "aprobada"]
        salida.append({**r, "estados": estados, "regresion_ok": reg_ok, "regresion_mal": reg_mal,
                       "resultado": resultado, "pendientes": pendientes})
    return salida


def indicadores(cons: dict, reqs: list[dict]) -> dict:
    planificadas = len(P.PRUEBAS)
    cuenta = defaultdict(int)
    for v in cons.values():
        cuenta[v["estado"]] += 1
    ejecutadas = cuenta["aprobada"] + cuenta["fallida"]
    con_diseno = sum(1 for r in P.REQUISITOS if r["criterios"] and (r["pruebas"] not in ("", "\u2014") or r["regresion"]))
    demostrados = sum(1 for r in reqs if r["resultado"].startswith("Demostrado"))
    pct = lambda a, b: round(100 * a / b, 1) if b else None  # noqa: E731
    return {
        "planificadas": planificadas, "aprobadas": cuenta["aprobada"], "fallidas": cuenta["fallida"],
        "bloqueadas": cuenta["bloqueada"], "no_ejecutadas": cuenta["no ejecutada"],
        "intermitentes": sum(v["intermitente"] for v in cons.values()),
        "requisitos": len(P.REQUISITOS), "requisitos_con_diseno": con_diseno, "requisitos_demostrados": demostrados,
        "parciales": sum(1 for r in reqs if r["resultado"].startswith("Parcial")),
        "cobertura_diseno": pct(con_diseno, len(P.REQUISITOS)),
        "ejecucion_plan": pct(ejecutadas, planificadas),
        "aprobacion_observada": pct(cuenta["aprobada"], ejecutadas),
        "logro_demostrado": pct(demostrados, len(P.REQUISITOS)),
    }


def resumen_runs(runs: list[dict]) -> list[dict]:
    salida = []
    for r in runs:
        c = r["contexto"]
        est = [x["estado"] for x in r["resultados"]]
        salida.append({"run": c["run"], "version": c["version"], "huella": c["huella_codigo"], "commit": c["commit"],
                       "entorno": c.get("entorno", ""), "inicio": c["inicio"], "fin": c.get("fin", ""),
                       "navegador": c["navegador"], "viewports": "; ".join(c["viewports"].values()),
                       "pruebas": len({x["prueba"] for x in r["resultados"]}), "resultados": len(est),
                       "aprobadas": est.count("aprobada"), "fallidas": est.count("fallida"),
                       "bloqueadas": est.count("bloqueada"), "evidencias": len(r["evidencias"]),
                       "base": c.get("base", ""), "secretos": c.get("secretos", ""), "pasarela": c.get("pasarela", ""),
                       "ejecutor": c.get("ejecutor", ""), "protocolo": c.get("protocolo", "")})
    return salida


def incidencias(runs: list[dict], cons_final: dict) -> list[dict]:
    salida = []
    for inc in RP.INCIDENCIAS:
        origen, nueva = [], []
        for r in runs:
            for res in r["resultados"]:
                if res["prueba"] != inc["prueba"]:
                    continue
                ref = f"{r['contexto']['run']} {res['viewport']}: {res['estado']} ({', '.join(res['evidencias'][:3])}\u2026)"
                (origen if r["contexto"]["version"] == BASE else nueva).append(ref)
        final = cons_final[inc["prueba"]]["estado"]
        salida.append({**inc, "origen": origen, "nueva_ejecucion": nueva,
                       "estado_final": "Cerrada" if final == "aprobada" else f"Abierta ({final} en {FINAL})"})
    return salida


def evidencias_por_prueba(runs: list[dict], version: str) -> dict:
    d = defaultdict(list)
    for r in runs:
        if r["contexto"]["version"] == version:
            for e in r["evidencias"]:
                d[e["prueba"]].append(e["id"])
    return d


# --- Excel

def excel(datos: dict, destino: Path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    cab = PatternFill("solid", fgColor="1F3864")
    blanca = Font(color="FFFFFF", bold=True)
    colores = {"aprobada": "E2EFDA", "fallida": "F8CBAD", "bloqueada": "FFE699", "no ejecutada": "D9D9D9",
               "Cerrada": "E2EFDA", "Demostrado en el entorno evaluado": "E2EFDA", "Parcialmente demostrado": "FFE699",
               "No demostrado": "F8CBAD"}

    def hoja(nombre, columnas, filas, anchos=None, nota=None):
        ws = wb.create_sheet(nombre[:31])
        inicio = 1
        if nota:
            ws.cell(row=1, column=1, value=nota).font = Font(italic=True)
            inicio = 3
        for j, c in enumerate(columnas, 1):
            x = ws.cell(row=inicio, column=j, value=c)
            x.fill, x.font = cab, blanca
            x.alignment = Alignment(wrap_text=True, vertical="center")
        for i, f in enumerate(filas, inicio + 1):
            for j, v in enumerate(f, 1):
                if isinstance(v, (list, tuple)):
                    v = "\n".join(str(z) for z in v)
                x = ws.cell(row=i, column=j, value=v)
                x.alignment = Alignment(wrap_text=True, vertical="top")
                if isinstance(v, str) and v in colores:
                    x.fill = PatternFill("solid", fgColor=colores[v])
        for j, a in enumerate(anchos or [20] * len(columnas), 1):
            ws.column_dimensions[get_column_letter(j)].width = a
        ws.freeze_panes = ws.cell(row=inicio + 1, column=1)
        ws.auto_filter.ref = f"A{inicio}:{get_column_letter(len(columnas))}{inicio + max(1, len(filas))}"
        return ws

    hoja("L\u00e9eme", ["Hoja", "Contenido"], [
        ("Entorno y versiones", "Ficha de los entornos E1/E2, versiones v3.0 y v3.1, huellas del c\u00f3digo y procedimiento de restauraci\u00f3n."),
        ("Inventario de flujos", "Flujos F01\u2013F16 con requisito, rol, pantalla, servicios, criticidad y estado inicial."),
        ("Recorridos y componentes", "Recorridos cr\u00edticos RC1\u2013RC3 y clasificaci\u00f3n real / sandbox / doble de prueba."),
        ("Criterios", "Criterios de aceptaci\u00f3n CA01\u2013CA22, definidos antes de ejecutar."),
        ("Fichas de prueba", "P01\u2013P22: precondiciones, procedimiento, resultado esperado, verificaci\u00f3n y restauraci\u00f3n."),
        ("Matriz de trazabilidad", "Requisito \u2192 flujo \u2192 pantalla \u2192 rol \u2192 servicio \u2192 criterio \u2192 prueba \u2192 ejecuci\u00f3n \u2192 evidencia \u2192 conclusi\u00f3n."),
        ("Registro de ejecuciones", "Cada prueba en cada ejecuci\u00f3n y viewport, con resultado esperado y observado."),
        ("\u00cdndice de evidencias", "Cada evidencia (E) con su archivo dentro de la carpeta evidencias/."),
        ("Incidencias", "INC01\u2013INC05 con origen, causa, correcci\u00f3n y nueva ejecuci\u00f3n."),
        ("Bit\u00e1cora", "Incrementos de integraci\u00f3n con versi\u00f3n, diferencia, cambio y prueba."),
        ("Contratos", "Llamadas del frontend comparadas con las rutas del API Gateway."),
        ("Regresi\u00f3n", "Suites automatizadas (pytest) por versi\u00f3n y base de datos."),
        ("Indicadores", "Cobertura del dise\u00f1o, ejecuci\u00f3n del plan, aprobaci\u00f3n observada y logro demostrado, por versi\u00f3n."),
        ("Conclusiones", "Matriz de conclusiones por requisito con l\u00edmites de validez y pr\u00f3xima acci\u00f3n."),
        ("Cambios del protocolo", "Versiones del protocolo y pruebas a repetir."),
        ("IDs", "R requisito \u00b7 F flujo \u00b7 RC recorrido \u00b7 CA criterio \u00b7 P prueba \u00b7 RUN ejecuci\u00f3n \u00b7 E evidencia \u00b7 INC incidencia \u00b7 I incremento \u00b7 REG regresi\u00f3n."),
    ], [28, 110])

    filas = [(v["version"], v["descripcion"], v["commit"], datos["huellas"].get(v["version"], ""), v["fecha"], v["carpeta"])
             for v in RP.VERSIONES]
    ws = hoja("Entorno y versiones", ["Versi\u00f3n", "Descripci\u00f3n", "Commit", "Huella del c\u00f3digo", "Fecha", "Carpeta"], filas,
              [10, 50, 38, 16, 12, 26])
    fila = len(filas) + 4
    for clave, valor in datos["entorno"].items():
        ws.cell(row=fila, column=1, value=clave).font = Font(bold=True)
        ws.cell(row=fila, column=2, value=valor).alignment = Alignment(wrap_text=True)
        fila += 1

    hoja("Inventario de flujos", ["ID", "Requisito", "Objetivo del usuario", "Rol", "Pantalla", "Servicios y protocolos", "Datos afectados",
                                  "Criticidad", "Justificaci\u00f3n", "Estado inicial (v3.0)", "Responsable", "Dependencia externa y tipo",
                                  "Criterio", "Recorrido"],
         [(f["id"], f["requisito"], f["objetivo"], f["rol"], f["pantalla"], f["servicios"], f["datos"], f["criticidad"],
           f["justificacion"], f["estado"], f["responsable"], f["dependencia"], f["criterio"], f["recorrido"]) for f in P.FLUJOS],
         [6, 9, 28, 14, 18, 36, 22, 9, 40, 26, 14, 26, 14, 10])

    ws = hoja("Recorridos y componentes", ["Recorrido", "Nombre", "Flujos", "Cubre", "Servicios", "Motivo"],
              [(r["id"], r["nombre"], r["flujos"], r["cubre"], r["servicios"], r["motivo"]) for r in P.RECORRIDOS],
              [10, 24, 22, 40, 36, 50])
    fila = len(P.RECORRIDOS) + 4
    for j, c in enumerate(["Componente", "Tipo", "Detalle"], 1):
        x = ws.cell(row=fila, column=j, value=c)
        x.fill, x.font = cab, blanca
    for comp in P.COMPONENTES:
        fila += 1
        for j, v in enumerate(comp, 1):
            ws.cell(row=fila, column=j, value=v).alignment = Alignment(wrap_text=True, vertical="top")

    hoja("Criterios", ["Criterio", "Descripci\u00f3n observable"], sorted(P.CRITERIOS.items()), [10, 140])
    hoja("Fichas de prueba", ["Prueba", "Recorrido", "Flujo", "Requisito", "Criterio", "Tipo", "Riesgo", "Precondiciones",
                              "Procedimiento", "Resultado esperado", "Verificaci\u00f3n", "Restauraci\u00f3n"],
         [(f["id"], f["recorrido"], f["flujo"], f["requisito"], f["criterio"], f["tipo"], f["riesgo"], f["precondiciones"],
           [f"{i}. {x}" for i, x in enumerate(f["procedimiento"], 1)], f["esperado"], f["verificacion"], f["restauracion"])
          for f in P.PRUEBAS], [7, 9, 12, 10, 8, 16, 30, 34, 46, 46, 30, 30])

    ev_final = datos["evidencias_por_prueba"]
    filas = []
    for r in datos["requisitos"]:
        for p in [x.strip() for x in r["pruebas"].split(",") if x.strip() and x.strip() != "\u2014"]:
            ficha = P.prueba(p)
            c = datos["consolidado_final"][p]
            filas.append((r["id"], r["texto"], ficha["flujo"], r["pantalla"], r["rol"], r["servicios"], ficha["criterio"], p,
                          ", ".join(c["runs"]) or "\u2014", f"{len(ev_final.get(p, []))} evidencias: " + ", ".join(ev_final.get(p, [])[:4])
                          + ("\u2026" if len(ev_final.get(p, [])) > 4 else ""), c["estado"], r["resultado"]))
        if r["regresion"]:
            filas.append((r["id"], r["texto"], r["flujos"], r["pantalla"], r["rol"], r["servicios"], "(regresi\u00f3n)",
                          r["regresion"], "REG02, REG03", "Reporte junit.xml de pytest", "aprobada" if r["regresion_ok"] else "fallida",
                          r["resultado"]))
    hoja("Matriz de trazabilidad", ["Requisito", "Descripci\u00f3n", "Flujo", "Pantalla", "Rol", "Servicio o integraci\u00f3n", "Criterio",
                                    "Prueba", f"Ejecuciones ({FINAL})", "Evidencias", "Resultado", "Conclusi\u00f3n del requisito"],
         filas, [9, 30, 14, 18, 14, 34, 10, 30, 16, 44, 11, 22])

    filas = []
    for r in datos["runs_detalle"]:
        for res in r["resultados"]:
            filas.append((r["contexto"]["run"], r["contexto"]["version"], r["contexto"]["huella_codigo"], r["contexto"].get("entorno", ""),
                          res["prueba"], res["criterio"], res["viewport"], res["dimensiones"]["descripcion"], res["inicio"], res["fin"],
                          res["estado"], res["esperado"], res["observado"], res.get("motivo", ""), "; ".join(res["notas"])[:600],
                          ", ".join(res["evidencias"]), ", ".join(res.get("referencias", []))[:500]))
    hoja("Registro de ejecuciones", ["Ejecuci\u00f3n", "Versi\u00f3n", "Huella", "Entorno", "Prueba", "Criterio", "Viewport", "Dimensiones",
                                     "Inicio", "Fin", "Estado", "Resultado esperado", "Resultado observado", "Motivo (bloqueo)",
                                     "Notas y preparaci\u00f3n de fallos", "Evidencias", "Referencias de correlaci\u00f3n"],
         filas, [9, 8, 13, 12, 7, 8, 10, 22, 20, 20, 10, 40, 50, 18, 36, 30, 40],
         nota=f"Regla de consolidaci\u00f3n: {P.REGLA_CONSOLIDACION}")

    hoja("\u00cdndice de evidencias", ["Evidencia", "Ejecuci\u00f3n", "Prueba", "Viewport", "Tipo", "Archivo (en evidencias/<RUN>/)", "Descripci\u00f3n",
                                  "Referencias"],
         [(e["id"], e["run"], e["prueba"], e["viewport"], e["tipo"], e["archivo"], e["descripcion"], e["referencias"][:400])
          for r in datos["runs_detalle"] for e in r["evidencias"]], [16, 9, 7, 10, 12, 34, 50, 60])

    hoja("Incidencias", ["ID", "Prueba", "Criterio", "Prioridad", "S\u00edntoma", "Impacto", "Pasos para reproducir", "Resultado esperado",
                         f"Ejecuci\u00f3n y evidencia de origen ({BASE})", "Causa", "Correcci\u00f3n", "Archivos", f"Nueva ejecuci\u00f3n ({FINAL})",
                         "Regresi\u00f3n", "Estado final"],
         [(i["id"], i["prueba"], i["criterio"], i["prioridad"], i["sintoma"], i["impacto"], i["reproducir"], i["esperado"], i["origen"],
           i["causa"], i["correccion"], i["archivos"], i["nueva_ejecucion"], datos["regresion_final"], i["estado_final"])
          for i in datos["incidencias"]], [8, 7, 8, 9, 34, 40, 30, 26, 40, 40, 44, 34, 40, 20, 14])

    hoja("Bit\u00e1cora", ["Incremento", "Fecha", "Versi\u00f3n", "Flujo", "Diferencia encontrada", "Cambio realizado", "Prueba asociada", "Estado",
                      "Siguiente acci\u00f3n", "Incidencia"],
         [(b["id"], b["fecha"], b["version"], b["flujo"], b["diferencia"], b["cambio"], b["prueba"], b["estado"], b["siguiente"],
           b.get("incidencia", "")) for b in RP.BITACORA], [10, 11, 12, 10, 44, 54, 30, 12, 24, 10])

    hoja("Contratos", ["L\u00ednea de api.js", "M\u00e9todo", "Ruta llamada por el frontend", "Ruta del Gateway", "Coincide"],
         [(f["linea"], f["metodo"], f["ruta_js"], f["ruta_gateway"], "s\u00ed" if f["coincide"] else "no") for f in datos["contratos"]],
         [14, 9, 60, 16, 10])

    filas = []
    for g in datos["regresiones"]:
        filas.append((g["id"], g["version"], g["entorno"], g["base"], g["fecha"], len(g["casos"]), g["aprobada"], g["fallida"], g["omitida"],
                      ", ".join(c["nombre"] for c in g["casos"] if c["estado"] == "fallida") or "\u2014", g["comando"]))
    hoja("Regresi\u00f3n", ["ID", "Versi\u00f3n", "Entorno", "Base de datos", "Fecha", "Pruebas", "Aprobadas", "Fallidas", "Omitidas",
                       "Fallidas (nombres)", "Comando"], filas, [8, 8, 8, 26, 11, 9, 10, 9, 9, 40, 50])

    filas = []
    for ver in (BASE, FINAL):
        ind = datos["indicadores"][ver]
        filas += [(ver, "Cobertura del dise\u00f1o", f"{ind['requisitos_con_diseno']} / {ind['requisitos']}", ind["cobertura_diseno"],
                   "Requisitos con criterios y pruebas definidos / requisitos en alcance. Mide planificaci\u00f3n, no logro."),
                  (ver, "Ejecuci\u00f3n del plan", f"{ind['aprobadas'] + ind['fallidas']} / {ind['planificadas']}", ind["ejecucion_plan"],
                   f"Pruebas distintas con resultado aprobado o fallido / planificadas. Bloqueadas: {ind['bloqueadas']}; "
                   f"no ejecutadas: {ind['no_ejecutadas']}."),
                  (ver, "Aprobaci\u00f3n observada", f"{ind['aprobadas']} / {ind['aprobadas'] + ind['fallidas']}", ind["aprobacion_observada"],
                   f"Pruebas distintas aprobadas / ejecutadas, con la regla de consolidaci\u00f3n. Intermitentes: {ind['intermitentes']}."),
                  (ver, "Logro demostrado", f"{ind['requisitos_demostrados']} / {ind['requisitos']}", ind["logro_demostrado"],
                   f"Requisitos con todos sus criterios cumplidos y evidencia suficiente / en alcance. Parciales: {ind['parciales']}.")]
    hoja("Indicadores", ["Versi\u00f3n", "Indicador", "C\u00e1lculo", "Porcentaje", "Definici\u00f3n e interpretaci\u00f3n"], filas, [9, 22, 12, 11, 90],
         nota="Los porcentajes no equivalen a una probabilidad de \u00e9xito en producci\u00f3n. Las versiones no se suman entre s\u00ed.")

    hoja("Conclusiones", ["Requisito", "Afirmaci\u00f3n", "Criterios", "Ejecuciones y evidencias", "Resultado", "L\u00edmite de validez",
                          "Riesgo pendiente", "Pr\u00f3xima acci\u00f3n"],
         [(c["requisito"], c["afirmacion"], c["criterios"], c["respaldo"], c["resultado"], c["limite"], c["riesgo"], c["accion"])
          for c in datos["conclusiones"]], [9, 50, 18, 40, 22, 40, 34, 34])

    hoja("Cambios del protocolo", ["Versi\u00f3n", "Fecha", "Cambio", "Pruebas a repetir"], P.CAMBIOS_PROTOCOLO, [9, 11, 80, 60])
    destino.parent.mkdir(parents=True, exist_ok=True)
    wb.save(destino)


LIMITE_GENERAL = ("Entorno E1: una m\u00e1quina, datos ficticios, m\u00f3vil emulado (Pixel 7), Vault compatible (vault-local) en lugar de HashiCorp; "
                  "no se prob\u00f3 concurrencia masiva ni dispositivos f\u00edsicos.")


def conclusiones(reqs: list[dict], cons: dict, ev: dict) -> list[dict]:
    salida = []
    for r in reqs:
        pruebas = [x.strip() for x in r["pruebas"].split(",") if x.strip() and x.strip() != "\u2014"]
        respaldo = "; ".join(f"{p} {cons[p]['estado']} ({', '.join(cons[p]['runs']) or 'sin ejecuci\u00f3n'}, {len(ev.get(p, []))} evidencias)"
                             for p in pruebas)
        respaldo += f"; regresi\u00f3n {'aprobada' if r['regresion_ok'] else 'con fallos: ' + ', '.join(r['regresion_mal'])}"
        limite, riesgo, accion = LIMITE_GENERAL, "Bajo en el alcance probado.", "Repetir en E2 (docker compose) con HashiCorp Vault."
        if r["id"] == "R04":
            limite += " El pago con tarjeta se valid\u00f3 con SandboxPay y con un doble del contrato de Webpay; P18 (Webpay real) requiere internet."
            riesgo = "Interoperabilidad con Transbank no demostrada hasta ejecutar P18."
            accion = "Ejecutar P18 en E2 con el ambiente de integraci\u00f3n de Transbank."
        if r["pendientes"]:
            riesgo = f"Pruebas sin aprobar en {FINAL}: {', '.join(r['pendientes'])}."
        salida.append({"requisito": r["id"], "afirmacion": r["texto"] + " funciona desde el frontend con los servicios reales.",
                       "criterios": r["criterios"], "respaldo": respaldo, "resultado": r["resultado"], "limite": limite,
                       "riesgo": riesgo, "accion": accion})
    return salida


def cadena_ejemplo(runs: list[dict]) -> dict | None:
    """P01 en la primera ejecucion de la version final, escritorio: pantalla, red, logs y base del mismo pedido."""
    r = next((x for x in runs if x["contexto"]["version"] == FINAL), None)
    if not r:
        return None
    carpeta = EVID / r["contexto"]["run"] / "P01-escritorio"
    red = json.loads((carpeta / "red.json").read_text(encoding="utf-8"))
    post = next(x for x in red if x["metodo"] == "POST" and x["ruta"] == "/api/orders" and x["estado"] == 201)
    rid, pedido = post["x_request_id"], post["respuesta"]["order"]["id"]
    lineas = [l for l in (carpeta / "logs.txt").read_text(encoding="utf-8").splitlines()
              if rid in l and "BD postgres" not in l][:14]
    lineas = [re_rid(l, rid) for l in lineas]
    bd = json.loads((carpeta / "base_de_datos.json").read_text(encoding="utf-8"))
    res = next(x for x in r["resultados"] if x["prueba"] == "P01" and x["viewport"] == "escritorio")
    ev = {e["tipo"]: e["id"] for e in r["evidencias"] if e["prueba"] == "P01" and e["viewport"] == "escritorio"}
    capt = [f"{e['id']} {e['descripcion']}" for e in r["evidencias"] if e["prueba"] == "P01" and e["viewport"] == "escritorio"
            and e["tipo"] == "captura"]
    return {"run": r["contexto"]["run"], "prueba": "P01", "viewport": "escritorio", "rid": rid, "pedido": pedido,
            "estado_pedido": post["estado"], "lineas": lineas, "capturas": capt, "ev_red": ev.get("red"), "ev_logs": ev.get("logs"),
            "ev_bd": ev.get("persistencia"), "resultado": res["estado"],
            "bd": [[c["descripcion"], json.dumps(c["filas"], ensure_ascii=False)[:300]] for c in bd if "despu" in c["descripcion"]
                   or "tras" in c["descripcion"] or "del pedido" in c["descripcion"]]}


def re_rid(linea: str, rid: str) -> str:
    return linea.replace(rid, rid[:8] + "\u2026")


def cargar_carga() -> dict | None:
    j = EVID / "CARGA01" / "resultados_carga.json"
    if not j.exists():
        return None
    datos = json.loads(j.read_text(encoding="utf-8"))
    nombres = {"catalogo": "Cat\u00e1logo an\u00f3nimo", "mis_pedidos_graphql": "Mis pedidos (GraphQL)",
               "crear_y_cancelar_pedido": "Crear y cancelar pedido"}
    filas = []
    for v in datos:
        cumple = v["p95_ms"] <= v["objetivo_p95_ms"] and v["tasa_error"] < 1
        filas.append([nombres.get(v["escenario"], v["escenario"]), str(v["throughput_rps"]).replace(".", ","),
                      str(v["p50_ms"]).replace(".", ","), str(v["p95_ms"]).replace(".", ","), f"{v['tasa_error']} %",
                      f"{v['objetivo_p95_ms']} ms", "s\u00ed" if cumple else "no"])
    return {"filas": filas, "condiciones": P.RENDIMIENTO_CONDICIONES + " Base de datos: PostgreSQL (E1)."}


def main():
    runs = cargar_runs()
    regs = cargar_regs()
    cons = {v: consolidar_pruebas(runs, v) for v in (BASE, FINAL)}
    reqs = {v: evaluar_requisitos(cons[v], regs, v) for v in (BASE, FINAL)}
    ind = {v: indicadores(cons[v], reqs[v]) for v in (BASE, FINAL)}
    ev = evidencias_por_prueba(runs, FINAL)
    huellas = {}
    for r in runs:
        huellas.setdefault(r["contexto"]["version"], r["contexto"]["huella_codigo"])
    reg_final = [g for g in regs if g["version"] == FINAL]
    datos = {
        "runs": resumen_runs(runs), "runs_detalle": runs, "regresiones": regs, "huellas": huellas,
        "consolidado_base": cons[BASE], "consolidado_final": cons[FINAL], "requisitos": reqs[FINAL], "requisitos_base": reqs[BASE],
        "indicadores": ind, "evidencias_por_prueba": ev, "incidencias": incidencias(runs, cons[FINAL]),
        "contratos": contratos.comparar(RAIZ), "conclusiones": conclusiones(reqs[FINAL], cons[FINAL], ev),
        "cadena_ejemplo": cadena_ejemplo(runs), "carga": cargar_carga(),
        "regresion_final": "; ".join(f"{g['id']}: {g['aprobada']} aprobadas, {g['fallida']} fallidas, {g['omitida']} omitidas"
                                     for g in reg_final),
        "entorno": {
            "E1 (ejecuciones de este informe)": "Linux, Python 3.13, PostgreSQL 16.2 local, vault-local (API HTTP de Vault KV v2), "
                                                "procesos de iniciar.py, Chromium de Playwright.",
            "E2 (despliegue declarado)": "docker compose: HashiCorp Vault 1.17, postgres:16-alpine, php:8.3-cli, python:3.12-slim.",
            "Configuraci\u00f3n sin secretos": ".env.example (crear_env.py genera valores al azar); las credenciales entre servicios y "
                                          "las URL de las bases las genera vault-init.",
            "Cuentas por rol (ficticias)": "ana / 1234 (cliente), ernesto / admin123 (administrador); usuarios de prueba creados por la API en cada ejecuci\u00f3n.",
            "Restauraci\u00f3n del estado inicial": "E1: python iniciar.py --postgres <url> --reiniciar-datos. E2: docker compose down -v; docker compose up -d. "
                                               "El ejecutor lo hace solo al iniciar cada RUN.",
            "Repetir la validaci\u00f3n": "python validacion/ejecutar.py --entorno docker --run RUNxx --version v3.1",
        },
    }
    DOCS.mkdir(exist_ok=True)
    excel(datos, DOCS / "matriz_trazabilidad.xlsx")
    salida = {k: v for k, v in datos.items() if k != "runs_detalle"}
    salida["fichas"] = P.PRUEBAS
    salida["criterios"] = P.CRITERIOS
    salida["flujos"] = P.FLUJOS
    salida["recorridos"] = P.RECORRIDOS
    salida["componentes"] = P.COMPONENTES
    salida["bitacora"] = RP.BITACORA
    salida["versiones"] = RP.VERSIONES
    salida["cambios_protocolo"] = P.CAMBIOS_PROTOCOLO
    salida["regla"] = P.REGLA_CONSOLIDACION
    salida["rendimiento_objetivos"] = P.RENDIMIENTO
    (DOCS / "informe_datos.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    for v in (BASE, FINAL):
        print(v, ind[v])
    print("Excel:", DOCS / "matriz_trazabilidad.xlsx")


if __name__ == "__main__":
    main()
