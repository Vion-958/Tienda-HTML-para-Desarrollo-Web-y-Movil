"""Entornos de ejecucion: E1 local (procesos de iniciar.py) y E2 docker compose."""

import csv
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import httpx

PUERTOS_INTERNOS = {"auth": 8100, "inventory": 9101, "orders": 9102, "clients": 9103, "payments": 9104, "graphql": 9200}
SERVICIOS_LOG = ["gateway", "auth", "inventory", "orders", "clients", "payments", "graphql"]

# Archivos que definen la version evaluada.
VERSIONADOS = ["servicios", "chocomania-frontend", "vault-local", "iniciar.py", "preparar_vault.py", "rotar.py",
               "docker-compose.yml", "Dockerfile", "requirements.txt", "requirements-dev.txt", ".env.example"]
EXCLUIR = {"__pycache__", ".pytest_cache", "logs"}


class Bloqueo(Exception):
    """El entorno no permitio preparar la prueba: el resultado es 'bloqueada'."""


def huella(codigo: Path) -> str:
    """Hash del codigo evaluado: identifica la version aunque no haya commit."""
    h = hashlib.sha256()
    for nombre in VERSIONADOS:
        base = codigo / nombre
        archivos = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())
        for p in archivos:
            rel = p.relative_to(codigo)
            if set(rel.parts) & EXCLUIR or p.suffix in {".db", ".pyc", ".log"}:
                continue
            h.update(str(rel).replace("\\", "/").encode())
            h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


def commit(codigo: Path) -> str:
    try:
        r = subprocess.run(["git", "-C", str(codigo), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        if r.returncode:
            return "sin repositorio git"
        sucio = subprocess.run(["git", "-C", str(codigo), "status", "--porcelain", "."], capture_output=True, text=True,
                               timeout=5).stdout.strip()
        return r.stdout.strip() + (" + cambios sin commit" if sucio else "")
    except (OSError, subprocess.SubprocessError):
        return "sin git"


class Entorno:
    nombre = ""
    gateway = "http://127.0.0.1:8000"
    codigo: Path

    @property
    def raiz_frontend(self) -> Path:
        return self.codigo / "chocomania-frontend"

    def descripcion(self) -> dict:
        return {"so": f"{platform.system()} {platform.release()}", "python": platform.python_version()}

    def esperar(self, url: str, segundos: float = 90):
        fin = time.time() + segundos
        while time.time() < fin:
            try:
                if httpx.get(url, timeout=3).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(1)
        raise Bloqueo(f"{url} no respondio en {segundos:.0f} s")


class EntornoLocal(Entorno):
    """E1: los servicios corren como procesos, con PostgreSQL y el Vault local compatible."""

    nombre = "E1"

    def __init__(self, codigo: Path, postgres: str, carpeta: Path):
        self.codigo, self.postgres, self.carpeta = codigo, postgres, carpeta
        sys.path.insert(0, str(codigo))
        import iniciar
        self.mod = iniciar
        self.procesos, self.info = {}, {}

    def descripcion(self) -> dict:
        import psycopg
        with psycopg.connect(self.postgres, autocommit=True) as c:
            pg = c.execute("SHOW server_version").fetchone()[0]
        return {**super().descripcion(), "entorno": "E1 local: procesos de iniciar.py",
                "secretos": "vault-local (API HTTP de Vault KV v2)", "base": f"PostgreSQL {pg}",
                "pasarela": "SandboxPay local (doble de prueba)"}

    def iniciar(self):
        """Estado inicial controlado: bases recreadas con los datos de prueba y secretos nuevos."""
        self.carpeta.mkdir(parents=True, exist_ok=True)
        orden = ["sitio"] + list(self.mod.ORDEN)
        self.procesos, self.info = self.mod.levantar(orden, carpeta_logs=self.carpeta, mostrar=lambda *_: None,
                                                     postgres=self.postgres, reiniciar_bd=True)
        self.esperar(self.gateway + "/api/products")

    def cerrar(self):
        if self.procesos:
            self.mod.detener(self.procesos)
            self.procesos = {}

    def detener_servicio(self, svc: str):
        pr = self.procesos[svc]
        pr.terminate()
        pr.wait(timeout=10)

    def levantar_servicio(self, svc: str):
        self.mod.arrancar(self.info["env"], [svc], self.carpeta, lambda *_: None, self.procesos)

    def logs(self, svc: str) -> list[str]:
        p = self.carpeta / f"{svc}.log"
        return p.read_text(encoding="utf-8", errors="replace").splitlines() if p.exists() else []

    def sql(self, consulta: str, params: tuple = ()) -> list[dict]:
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(self.postgres, autocommit=True, row_factory=dict_row) as c:
            cur = c.execute(consulta, params or None)
            return [dict(f) for f in cur.fetchall()] if cur.description else []


class EntornoDocker(Entorno):
    """E2: docker compose con HashiCorp Vault y postgres:16-alpine."""

    nombre = "E2"
    gateway = "http://localhost:8000"

    def __init__(self, codigo: Path):
        self.codigo = codigo
        self.desde = None

    def dc(self, *args, entrada: str | None = None, timeout: int = 300) -> subprocess.CompletedProcess:
        # Las pruebas automaticas usan el sandbox: el formulario de Webpay se prueba a mano (P18).
        env = {**os.environ, "PASARELA_PROVEEDOR": "sandbox"}
        r = subprocess.run(["docker", "compose", *args], cwd=self.codigo, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", input=entrada, timeout=timeout, env=env)
        return r

    def descripcion(self) -> dict:
        v = self.dc("version", "--short").stdout.strip()
        pg = self.sql("SHOW server_version")[0]["server_version"]
        vault = self.dc("exec", "-T", "vault", "vault", "version").stdout.strip()
        return {**super().descripcion(), "entorno": f"E2 docker compose {v}", "secretos": vault or "HashiCorp Vault",
                "base": f"PostgreSQL {pg} (contenedor)", "pasarela": "SandboxPay en contenedor (PASARELA_PROVEEDOR=sandbox durante la ejecuci\u00f3n autom\u00e1tica)"}

    def iniciar(self):
        if not (self.codigo / ".env").exists():
            raise Bloqueo("Falta .env: ejecuta python crear_env.py")
        self.dc("down", "-v")
        r = self.dc("up", "-d", "--build", timeout=900)
        if r.returncode:
            raise Bloqueo("docker compose up fallo: " + r.stderr[-500:])
        self.desde = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 5)) + "Z"
        self.esperar(self.gateway + "/api/products", 180)

    def cerrar(self):
        pass

    def detener_servicio(self, svc: str):
        if self.dc("stop", "-t", "5", svc).returncode:
            raise Bloqueo(f"no se pudo detener {svc}")

    def levantar_servicio(self, svc: str):
        if self.dc("start", svc).returncode:
            raise Bloqueo(f"no se pudo levantar {svc}")
        codigo = (f"import httpx,sys;sys.exit(0 if httpx.get('http://{svc}:{PUERTOS_INTERNOS[svc]}/health',"
                  f"timeout=2).status_code==200 else 1)")
        fin = time.time() + 60
        while time.time() < fin:
            if self.dc("exec", "-T", "gateway", "python", "-c", codigo).returncode == 0:
                return
            time.sleep(1)
        raise Bloqueo(f"{svc} no respondio tras levantarlo")

    def logs(self, svc: str) -> list[str]:
        args = ["logs", "--no-color", "--no-log-prefix"] + (["--since", self.desde] if self.desde else []) + [svc]
        return self.dc(*args).stdout.splitlines()

    def sql(self, consulta: str, params: tuple = ()) -> list[dict]:
        for p in params:
            valor = "NULL" if p is None else str(p) if isinstance(p, (int, float)) else "'" + str(p).replace("'", "''") + "'"
            consulta = consulta.replace("%s", valor, 1)
        r = self.dc("exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "chocomania", "--csv", "-v",
                    "ON_ERROR_STOP=1", "-c", consulta)
        if r.returncode:
            raise Bloqueo("psql: " + r.stderr.strip()[-300:])
        filas = list(csv.DictReader(io.StringIO(r.stdout)))
        return [{k: _numero(v) for k, v in f.items()} for f in filas]


def _numero(v: str):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except ValueError:
        try:
            return float(v)
        except ValueError:
            return v


def guardar_json(ruta: Path, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

