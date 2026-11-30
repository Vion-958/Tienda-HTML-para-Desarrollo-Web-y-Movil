"""Webpay Plus de punta a punta contra el doble de prueba (sin internet).
Navegador -> Gateway -> payments -> doble de Webpay -> retorno al Gateway -> payments confirma -> orders."""

import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright  # noqa: E402

import iniciar  # noqa: E402

G = "http://127.0.0.1:8000"
DOBLE = "http://127.0.0.1:9310"
PRUEBAS = Path(__file__).resolve().parents[1]


def _reiniciar_payments(stack, extra: dict):
    procesos = stack["procesos"]
    procesos["payments"].terminate()
    procesos["payments"].wait(timeout=10)
    env = dict(stack["env"])
    env["payments"] = {**env["payments"], **extra}
    iniciar.arrancar(env, ["payments"], stack["logs"], lambda *_: None, procesos)


@pytest.fixture(scope="module")
def webpay(stack):
    if not shutil.which("php"):
        pytest.skip("Se necesita php para servir el sitio")
    doble = subprocess.Popen([sys.executable, "-m", "uvicorn", "webpay_doble:app", "--port", "9310", "--log-level", "warning"],
                             cwd=PRUEBAS)
    for _ in range(50):
        try:
            httpx.get(DOBLE + "/docs", timeout=1)
            break
        except httpx.HTTPError:
            time.sleep(0.2)
    _reiniciar_payments(stack, {"PASARELA_PROVEEDOR": "webpay", "WEBPAY_URL": DOBLE})
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            yield b
            b.close()
    finally:
        _reiniciar_payments(stack, {})
        doble.terminate()


@pytest.fixture(scope="module")
def cliente(webpay):
    """Un usuario para todo el modulo: el Gateway limita los registros a 5 por minuto."""
    nombre = f"wp{int(time.time() * 1000) % 10_000_000}"
    with httpx.Client(base_url=G, timeout=15) as c:
        for _ in range(10):
            r = c.post("/auth/register", json={"username": nombre, "password": "clave1234"})
            if r.status_code != 429:
                break
            time.sleep(7)
        assert r.status_code == 201, r.text
        assert c.put("/api/clients/me", json={"nombre": "Cliente Webpay", "email": f"{nombre}@example.com",
                                              "telefono": "+56911112222"}).status_code == 200
    return nombre


@pytest.fixture
def pagina(webpay):
    # No se llama 'page' para que pytest-playwright no adelante este modulo (y sus pedidos) en la sesion.
    ctx = webpay.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.on("dialog", lambda d: d.accept())
    yield pg
    ctx.close()


def comprar_con_tarjeta(pg, usuario: str) -> int:
    pg.goto(f"{G}/cuenta.php")
    pg.fill("#username", usuario)
    pg.fill("#password", "clave1234")
    pg.click("#loginBtn")
    expect(pg.locator("#accountName")).to_have_text(usuario)
    pg.goto(f"{G}/producto.php?id=choco-8")
    pg.get_by_text("Agregar al carrito").click()
    pg.goto(f"{G}/carrito.php")
    pg.fill("#apellido", "Webpay")
    pg.click("[data-delivery=tienda]")
    pg.check("#aceptaTerminos")
    for _ in range(4):
        with pg.expect_response("**/api/orders") as r:
            pg.click("#confirmarBtn")
        if r.value.status != 429:
            break
        # Las pruebas anteriores agotan el limite de pedidos por minuto de esta IP: se espera como lo haria un cliente.
        time.sleep(int(r.value.headers.get("retry-after", "15")) + 1)
    pid = r.value.json()["order"]["id"]
    pg.wait_for_url("**/webpayserver/initTransaction")
    expect(pg.locator("#aviso")).to_contain_text("DOBLE DE PRUEBA")
    return pid


def test_W01_pago_aprobado_en_webpay_marca_el_pedido_pagado(pagina, cliente):
    pid = comprar_con_tarjeta(pagina, cliente)
    pagina.click("#aprobar")
    pagina.wait_for_url("**/cuenta.php**")
    expect(pagina.locator("#orderActionMsg")).to_contain_text("Pago aprobado")
    expect(pagina.locator(f'#ordersTable tr[data-order-id="{pid}"]')).to_contain_text("Pagado")
    assert pagina.request.get(f"{G}/api/orders/{pid}").json()["order"]["estado"] == "pagado"


def test_W02_rechazo_y_reintento(pagina, cliente):
    pid = comprar_con_tarjeta(pagina, cliente)
    pagina.click("#rechazar")
    pagina.wait_for_url("**/cuenta.php**")
    fila = pagina.locator(f'#ordersTable tr[data-order-id="{pid}"]')
    expect(fila).to_contain_text("Rechazado")
    fila.locator("button", has_text="Pagar").click()
    pagina.wait_for_url("**/webpayserver/initTransaction")
    pagina.click("#aprobar")
    pagina.wait_for_url("**/cuenta.php**")
    expect(pagina.locator(f'#ordersTable tr[data-order-id="{pid}"]')).to_contain_text("Pagado")


def test_W03_anular_en_webpay_deja_el_pedido_pendiente(pagina, cliente):
    pid = comprar_con_tarjeta(pagina, cliente)
    pagina.click("#anular")
    pagina.wait_for_url("**/cuenta.php**")
    fila = pagina.locator(f'#ordersTable tr[data-order-id="{pid}"]')
    expect(fila).to_contain_text("Pendiente de pago")
    expect(fila.locator("button", has_text="Pagar")).to_be_visible()


def test_W04_retorno_repetido_no_reprocesa_y_token_desconocido_no_cambia_nada(pagina, cliente):
    pid = comprar_con_tarjeta(pagina, cliente)
    with pagina.expect_request("**/api/payments/webpay/retorno") as req:
        pagina.click("#aprobar")
    pagina.wait_for_url("**/cuenta.php**")
    token = req.value.post_data.split("token_ws=")[1]
    # El navegador recarga el retorno: payments ya proceso el pago y no vuelve a confirmar.
    r = httpx.post(f"{G}/api/payments/webpay/retorno", data={"token_ws": token}, follow_redirects=False)
    assert r.status_code == 303 and "pago=aprobado" in r.headers["location"]
    r = httpx.post(f"{G}/api/payments/webpay/retorno", data={"token_ws": "0" * 64}, follow_redirects=False)
    assert r.status_code == 303 and "pago=error" in r.headers["location"]
    assert pagina.request.get(f"{G}/api/orders/{pid}").json()["order"]["estado"] == "pagado"
