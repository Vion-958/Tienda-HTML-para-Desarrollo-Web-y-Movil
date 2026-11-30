"""Registro de evidencias: capturas, red saneada, logs por X-Request-ID y consultas a la base."""

import json
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from entorno import SERVICIOS_LOG, Bloqueo, guardar_json

ZONA = ZoneInfo("America/Santiago")
RID = re.compile(r"rid=([0-9a-f]{32})")
HEX32 = re.compile(r"[0-9a-f]{32}")
SENSIBLES = re.compile(r"pass|clave|token|secret|cookie|authorization|firma|hash|sal$", re.I)
CABECERAS = {"content-type", "x-request-id", "retry-after", "location", "cache-control"}


def ahora() -> str:
    return datetime.now(ZONA).isoformat(timespec="seconds")


def sanear(valor):
    """Quita contrasenas, tokens y cookies antes de guardar."""
    if isinstance(valor, dict):
        return {k: ("[oculto]" if SENSIBLES.search(k) else sanear(v)) for k, v in valor.items()}
    if isinstance(valor, list):
        return [sanear(v) for v in valor]
    return valor


def _cuerpo(texto):
    if texto is None:
        return None
    try:
        return sanear(json.loads(texto))
    except (ValueError, TypeError):
        return texto[:300] if isinstance(texto, str) else None


class Fallo(Exception):
    """Un paso esperado no ocurrio: la prueba queda 'fallida'."""


class Ejecucion:
    """Una ejecucion (RUNxx): carpeta, contexto e indice de evidencias."""

    def __init__(self, run: str, carpeta: Path, contexto: dict):
        self.run, self.carpeta, self.contexto = run, carpeta, contexto
        self.evidencias, self.resultados, self.n = [], [], 0
        carpeta.mkdir(parents=True, exist_ok=True)

    def nueva_evidencia(self, prueba: str, viewport: str, tipo: str, archivo: Path, descripcion: str, refs=()) -> str:
        self.n += 1
        eid = f"{self.run}-E{self.n:03d}"
        self.evidencias.append(dict(id=eid, run=self.run, prueba=prueba, viewport=viewport, tipo=tipo,
                                    archivo=str(archivo.relative_to(self.carpeta)).replace("\\", "/"),
                                    descripcion=descripcion, referencias=", ".join(sorted(set(refs)))))
        return eid

    def guardar(self):
        guardar_json(self.carpeta / "ejecucion.json", {"contexto": self.contexto, "resultados": self.resultados})
        guardar_json(self.carpeta / "evidencias.json", self.evidencias)
        lineas = ["id;prueba;viewport;tipo;archivo;descripcion;referencias"]
        lineas += [";".join(str(e[k]).replace(";", ",") for k in
                            ("id", "prueba", "viewport", "tipo", "archivo", "descripcion", "referencias"))
                   for e in self.evidencias]
        (self.carpeta / "indice_evidencias.csv").write_text("\n".join(lineas) + "\n", encoding="utf-8")


class Prueba:
    """Contexto de una prueba en un viewport: registra red, verificaciones y evidencias."""

    def __init__(self, ej: Ejecucion, entorno, ficha: dict, viewport: str, pagina, dimensiones: dict):
        self.ej, self.entorno, self.ficha, self.viewport = ej, entorno, ficha, viewport
        self.page, self.dimensiones = pagina, dimensiones
        self.carpeta = ej.carpeta / f"{ficha['id']}-{viewport}"
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.red, self.verificaciones, self.notas, self.claves = [], [], [], set()
        self.evid, self.capturas, self.consultas = [], 0, []
        self.inicio = ahora()
        self.escuchar(pagina)

    # --- red

    def escuchar(self, pagina):
        pagina.on("requestfinished", self._terminada)
        pagina.on("requestfailed", self._fallida)

    def _interesa(self, url: str) -> bool:
        return url.startswith(self.entorno.gateway) and ("/api/" in url or "/auth/" in url)

    def _terminada(self, req):
        if not self._interesa(req.url):
            return
        try:
            resp = req.response()
            cab = resp.headers if resp else {}
            try:
                cuerpo = _cuerpo(resp.text()) if resp else None
            except Exception:
                cuerpo = None
            self._anotar(req.method, req.url, resp.status if resp else 0, req.post_data, cab, cuerpo, "navegador")
        except Exception as e:  # la pagina pudo cerrarse
            self.notas.append(f"no se pudo leer una respuesta: {type(e).__name__}")

    def _fallida(self, req):
        if self._interesa(req.url):
            self._anotar(req.method, req.url, 0, req.post_data, {}, None, "navegador",
                         error=req.failure or "respuesta perdida")

    def _anotar(self, metodo, url, estado, enviado, cabeceras, cuerpo, origen, error=None):
        rid = cabeceras.get("x-request-id", "")
        if rid:
            self.claves.add(rid)
        self.red.append(dict(hora=ahora(), origen=origen, metodo=metodo, ruta=url.replace(self.entorno.gateway, ""),
                             estado=estado, x_request_id=rid,
                             cabeceras_respuesta={k: v for k, v in cabeceras.items() if k.lower() in CABECERAS},
                             enviado=_cuerpo(enviado), respuesta=cuerpo, error=error))

    def api(self, metodo: str, ruta: str, cuerpo=None, contexto=None):
        """Llamada directa con la sesion del navegador; queda en la red como 'api'."""
        req = (contexto or self.page.context).request
        r = req.fetch(self.entorno.gateway + ruta, method=metodo,
                      data=json.dumps(cuerpo) if cuerpo is not None else None,
                      headers={"Content-Type": "application/json"} if cuerpo is not None else None)
        texto = r.text()
        self._anotar(metodo, self.entorno.gateway + ruta, r.status, json.dumps(cuerpo) if cuerpo is not None else None,
                     r.headers, _cuerpo(texto), "api")
        try:
            return r.status, json.loads(texto)
        except ValueError:
            return r.status, None

    # --- verificaciones

    def verificar(self, criterio: str, esperado, observado, ok: bool, critico=False):
        self.verificaciones.append(dict(criterio=criterio, esperado=str(esperado), observado=str(observado), ok=bool(ok)))
        if critico and not ok:
            raise Fallo(criterio)
        return ok

    def esperar(self, criterio: str, accion, esperado: str, timeout=10000, critico=True):
        """Ejecuta una espera de Playwright; si no se cumple, queda como verificacion fallida."""
        try:
            accion(timeout)
            return self.verificar(criterio, esperado, esperado, True)
        except Exception as e:
            obs = str(e).split("\n")[0][:240]
            return self.verificar(criterio, esperado, f"no ocurri\u00f3 en {timeout / 1000:.0f} s ({obs})", False, critico)

    def texto(self, selector: str) -> str:
        loc = self.page.locator(selector)
        return loc.inner_text().strip() if loc.count() and loc.first.is_visible() else ""

    # --- evidencias

    def captura(self, descripcion: str, pagina=None):
        self.capturas += 1
        archivo = self.carpeta / f"captura_{self.capturas:02d}.png"
        (pagina or self.page).screenshot(path=str(archivo), full_page=True)
        try:
            import oxipng  # compresion sin perdida, opcional
            oxipng.optimize(str(archivo), level=2)
        except ImportError:
            pass
        self.evid.append(self.ej.nueva_evidencia(self.ficha["id"], self.viewport, "captura", archivo, descripcion))

    def sql(self, descripcion: str, consulta: str, params: tuple = ()) -> list[dict]:
        filas = self.entorno.sql(consulta, params)
        self.consultas.append(dict(hora=ahora(), descripcion=descripcion, consulta=" ".join(consulta.split()),
                                   parametros=list(params), filas=filas))
        return filas

    def detener(self, svc: str):
        self.notas.append(f"{ahora()} preparaci\u00f3n del fallo: {svc} detenido")
        self.entorno.detener_servicio(svc)

    def levantar(self, svc: str):
        self.entorno.levantar_servicio(svc)
        self.notas.append(f"{ahora()} {svc} levantado de nuevo")

    def referencias(self) -> list[str]:
        """Claves cortas para el indice: pedidos, pagos y X-Request-ID de las operaciones que cambian datos o fallan."""
        refs = {c for c in self.claves if c.startswith("pedido=") or c.startswith("PAY-")}
        refs |= {r["x_request_id"] for r in self.red if r["x_request_id"] and (r["metodo"] != "GET" or r["estado"] >= 400)
                 and r["ruta"] not in ("/auth/login", "/auth/me")}
        return sorted(refs)

    def _lineas_log(self) -> list[str]:
        """Lineas con las claves; luego suma las solicitudes encadenadas (por ejemplo, el aviso de la pasarela)."""
        logs = {}
        for svc in SERVICIOS_LOG:
            try:
                logs[svc] = self.entorno.logs(svc)
            except Bloqueo:
                logs[svc] = []
        negocio = {c for c in self.claves if not HEX32.fullmatch(c)}
        encadenadas = {m for ls in logs.values() for l in ls if any(k in l for k in negocio) for m in RID.findall(l)}
        claves = self.claves | encadenadas
        propias = [(svc, l) for svc, ls in logs.items() for l in ls if any(c in l for c in claves)]
        self.claves = claves
        propias.sort(key=lambda x: x[1][:23])  # orden por hora entre servicios
        return [f"[{svc}] {l}" for svc, l in propias]

    def cerrar(self, estado: str, observado: str):
        time.sleep(1.2)  # deja que los servicios escriban sus logs
        texto_red = json.dumps(self.red, ensure_ascii=False)
        self.claves |= set(re.findall(r"PAY-[A-F0-9]{8,}", texto_red))
        if self.red:
            archivo = self.carpeta / "red.json"
            guardar_json(archivo, self.red)
            self.evid.append(self.ej.nueva_evidencia(self.ficha["id"], self.viewport, "red", archivo,
                                                     f"{len(self.red)} solicitudes al API Gateway (saneadas)", self.referencias()))
        if self.claves:
            archivo = self.carpeta / "logs.txt"
            lineas = self._lineas_log()
            archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
            self.evid.append(self.ej.nueva_evidencia(self.ficha["id"], self.viewport, "logs", archivo,
                                                     f"{len(lineas)} l\u00edneas de log de los servicios con los X-Request-ID, "
                                                     f"pedidos y pagos de la prueba", self.referencias()))
        if self.consultas:
            archivo = self.carpeta / "base_de_datos.json"
            guardar_json(archivo, self.consultas)
            self.evid.append(self.ej.nueva_evidencia(self.ficha["id"], self.viewport, "persistencia", archivo,
                                                     f"{len(self.consultas)} consultas a PostgreSQL"))
        resultado = dict(prueba=self.ficha["id"], viewport=self.viewport, dimensiones=self.dimensiones,
                         criterio=self.ficha["criterio"], inicio=self.inicio, fin=ahora(), estado=estado,
                         esperado=self.ficha["esperado"], observado=observado, verificaciones=self.verificaciones,
                         notas=self.notas, evidencias=self.evid, x_request_ids=sorted(c for c in self.claves if len(c) == 32 and "=" not in c),
                         referencias=self.referencias())
        guardar_json(self.carpeta / "resultado.json", resultado)
        self.ej.resultados.append(resultado)
        return resultado
