"""Pruebas P01-P16: cada una recorre el frontend y corrobora con la red, los logs y la base."""

import json
import re

from playwright.sync_api import expect

from evidencias import Fallo, Prueba, _cuerpo

ESTADOS = {"pendiente_pago": "Pendiente de pago", "pagado": "Pagado", "en_preparacion": "En preparaci\u00f3n",
           "listo_retiro": "Listo para retiro", "despachado": "Despachado", "entregado": "Entregado",
           "cancelado": "Cancelado"}
PAGOS = {"pendiente": "Pendiente", "aprobado": "Aprobado", "rechazado": "Rechazado", "anulado": "Anulado"}
VISIBLE = "estado NOT IN ('creando', 'fallido')"


# --- pasos comunes

def entrar(p: Prueba, usuario: dict, pagina=None):
    pg = pagina or p.page
    pg.goto(f"{p.entorno.gateway}/cuenta.php")
    pg.fill("#username", usuario["username"])
    pg.fill("#password", usuario["clave"])
    pg.click("#loginBtn")
    p.esperar(f"sesi\u00f3n iniciada como {usuario['username']}",
              lambda t: expect(pg.locator("#accountName")).to_have_text(usuario["username"], timeout=t),
              "Mi cuenta muestra el usuario")


def agregar(p: Prueba, producto: str, cantidad: int = 1):
    pg = p.page
    pg.goto(f"{p.entorno.gateway}/producto.php?id={producto}")
    p.esperar(f"detalle de {producto} cargado", lambda t: pg.locator("#qtyInc").wait_for(timeout=t),
              "bot\u00f3n de cantidad visible")
    for _ in range(cantidad - 1):
        pg.click("#qtyInc")
    pg.get_by_text("Agregar al carrito").click()


def ir_al_carrito(p: Prueba, metodo: str):
    pg = p.page
    pg.goto(f"{p.entorno.gateway}/carrito.php")
    p.esperar("formulario de contacto visible", lambda t: pg.locator("#contactPanel").wait_for(timeout=t),
              "#contactPanel visible")
    p.esperar("perfil precargado", lambda t: expect(pg.locator("#correo")).not_to_have_value("", timeout=t),
              "correo precargado desde clients", critico=False)
    if not pg.input_value("#apellido"):
        pg.fill("#apellido", "Prueba")
    if not pg.input_value("#telefono"):
        pg.fill("#telefono", "+56900000000")
    pg.click("[data-delivery=tienda]")
    pg.check(f"input[name=metodoPago][value={metodo}]")
    pg.check("#aceptaTerminos")


def confirmar(p: Prueba):
    p.page.click("#confirmarBtn")


def pedido_creado(p: Prueba) -> int | None:
    for r in reversed(p.red):
        if r["metodo"] == "POST" and r["ruta"] == "/api/orders" and r["estado"] == 201 and r["respuesta"]:
            return r["respuesta"]["order"]["id"]
    return None


def fila(p: Prueba, pid: int, pagina=None):
    return (pagina or p.page).locator(f'#ordersTable tr[data-order-id="{pid}"]')


def pedidos_visibles(p: Prueba, user_id: str) -> int:
    return p.sql(f"Pedidos visibles de {user_id}",
                 f"SELECT count(*) AS n FROM orders.pedidos WHERE user_id = %s AND {VISIBLE}", (user_id,))[0]["n"]


def stock(p: Prueba, producto: str, cuando: str) -> int:
    return p.sql(f"Stock de {producto} ({cuando})", "SELECT stock FROM inventory.productos WHERE id = %s",
                 (producto,))[0]["stock"]


def correlacionar(p: Prueba, pid):
    if pid:
        p.claves.update({f"pedido={pid}", f"id={pid} ", f"/{pid}/", f"pedido_id={pid}"})


def nuevo_contexto(p: Prueba):
    ctx = p.page.context.browser.new_context(**p.dimensiones["opciones"])
    pg = ctx.new_page()
    pg.on("dialog", lambda d: d.accept())
    p.escuchar(pg)
    return ctx, pg


def pagar_en_sandbox(p: Prueba, aprobar: bool):
    pg = p.page
    p.esperar("el navegador llega a SandboxPay", lambda t: pg.wait_for_url("**/checkout/**", timeout=t),
              "URL /checkout/\u2026 de la pasarela sandbox")
    p.captura("SandboxPay con el monto del pedido")
    pg.click("#aprobar" if aprobar else "#rechazar")
    p.esperar("vuelve a Mi cuenta", lambda t: pg.wait_for_url("**/cuenta.php**", timeout=t), "URL cuenta.php")


# --- RC1 comprar y pagar

def p01(p: Prueba, d):
    u, pg = d["cliente"], p.page
    entrar(p, u)
    antes = stock(p, "choco-6", "antes")
    agregar(p, "choco-6")
    ir_al_carrito(p, "tarjeta")
    p.captura("Carrito listo para confirmar con tarjeta")
    confirmar(p)
    pagar_en_sandbox(p, True)
    pid = pedido_creado(p)
    correlacionar(p, pid)
    p.verificar("POST /api/orders responde 201 con el pedido", "201 y order.id", f"order.id={pid}", pid is not None, critico=True)
    p.esperar("mensaje de pago aprobado",
              lambda t: expect(pg.locator("#orderActionMsg")).to_contain_text("Pago aprobado", timeout=t),
              "\u00abPago aprobado\u00bb", critico=False)
    p.esperar("fila del pedido \u00abPagado\u00bb", lambda t: expect(fila(p, pid)).to_contain_text("Pagado", timeout=t), "Pagado")
    p.captura(f"Mis pedidos con el pedido #{pid} pagado")
    ped = p.sql("Pedido tras el pago", "SELECT id, user_id, estado, total, pago_id FROM orders.pedidos WHERE id = %s", (pid,))[0]
    pagos = p.sql("Pagos del pedido", "SELECT id, estado, monto, metodo FROM payments.pagos WHERE pedido_id = %s", (pid,))
    res = p.sql("Reserva del pedido", "SELECT producto_id, cantidad, estado FROM inventory.reservas WHERE pedido_id = %s", (pid,))
    despues = stock(p, "choco-6", "despu\u00e9s")
    p.verificar("pedido pagado en orders", "estado = pagado", ped["estado"], ped["estado"] == "pagado")
    aprobados = [x for x in pagos if x["estado"] == "aprobado"]
    p.verificar("un solo pago aprobado con el monto del pedido", f"1 aprobado de {ped['total']}",
                f"{len(aprobados)} aprobado(s): {[x['monto'] for x in aprobados]}",
                len(aprobados) == 1 and aprobados[0]["monto"] == ped["total"])
    p.verificar("stock de choco-6 baja en 1", antes - 1, despues, despues == antes - 1)
    p.verificar("reserva confirmada", "1 reserva de 1 unidad", res, len(res) == 1 and res[0]["cantidad"] == 1)
    pg.reload()
    p.esperar("persiste al recargar", lambda t: expect(fila(p, pid)).to_contain_text("Pagado", timeout=t), "Pagado", critico=False)
    ctx, otra = nuevo_contexto(p)
    try:
        entrar(p, u, otra)
        p.esperar("persiste en una sesi\u00f3n nueva", lambda t: expect(fila(p, pid, otra)).to_contain_text("Pagado", timeout=t),
                  "Pagado", critico=False)
        p.captura("Sesi\u00f3n nueva: el pedido sigue pagado", otra)
    finally:
        ctx.close()


def p02(p: Prueba, d):
    u, pg = d["cliente"], p.page
    entrar(p, u)
    n0 = stock(p, "choco-4", "antes")
    agregar(p, "choco-4", n0)
    p.notas.append(f"carrito con {n0} unidades de choco-4 (todo el stock disponible)")
    # Otro cliente compra 1 unidad mientras tanto.
    ctx, otra = nuevo_contexto(p)
    try:
        entrar(p, d["otro"], otra)
        st, cuerpo = p.api("POST", "/api/orders", {"items": [{"producto_id": "choco-4", "cantidad": 1}], "entrega": "retiro",
                                                   "metodo_pago": "transferencia"}, otra.context)
        otro_pid = (cuerpo or {}).get("order", {}).get("id")
        p.notas.append(f"otro cliente cre\u00f3 el pedido {otro_pid} ({st}) antes de la confirmaci\u00f3n")
        if st != 201:
            raise Fallo("no se pudo preparar la compra del otro cliente")
        n1 = stock(p, "choco-4", "tras la compra del otro cliente")
        visibles = pedidos_visibles(p, u["user_id"])
        ir_al_carrito(p, "transferencia")
        confirmar(p)
        p.esperar("mensaje de falta de stock",
                  lambda t: expect(pg.locator("#checkoutMsg")).to_contain_text("No hay stock suficiente", timeout=t),
                  "\u00abNo hay stock suficiente\u2026\u00bb", critico=False)
        p.captura("Mensaje de stock insuficiente")
        ultimo = next((r for r in reversed(p.red) if r["ruta"] == "/api/orders" and r["origen"] == "navegador"), None)
        p.verificar("POST /api/orders responde 409", 409, ultimo and ultimo["estado"], bool(ultimo) and ultimo["estado"] == 409)
        p.verificar("no se crea un pedido visible", visibles, pedidos_visibles(p, u["user_id"]),
                    pedidos_visibles(p, u["user_id"]) == visibles)
        n2 = stock(p, "choco-4", "despu\u00e9s")
        p.verificar("stock sin cambios por el intento rechazado", n1, n2, n1 == n2)
        p.verificar("el carrito se conserva", "choco-4 en el carrito", pg.evaluate("ChocoCart.getItems().length"),
                    pg.evaluate("ChocoCart.getItems().length") == 1)
        p.api("POST", f"/api/orders/{otro_pid}/cancel", None, otra.context)
    finally:
        ctx.close()


def p03(p: Prueba, d):
    u, pg = d["cliente"], p.page
    entrar(p, u)
    agregar(p, "choco-6")
    ir_al_carrito(p, "tarjeta")
    confirmar(p)
    pagar_en_sandbox(p, False)
    pid = pedido_creado(p)
    correlacionar(p, pid)
    p.verificar("pedido creado", "order.id", pid, pid is not None, critico=True)
    f = fila(p, pid)
    p.esperar("pedido sigue pendiente", lambda t: expect(f).to_contain_text("Pendiente de pago", timeout=t), "Pendiente de pago")
    p.esperar("pago rechazado visible", lambda t: expect(f).to_contain_text("Rechazado", timeout=t), "Rechazado", critico=False)
    p.esperar("bot\u00f3n Pagar disponible", lambda t: f.locator("button", has_text="Pagar").wait_for(timeout=t), "bot\u00f3n \u00abPagar\u00bb")
    p.captura("Pedido pendiente con pago rechazado y opci\u00f3n de pagar")
    f.locator("button", has_text="Pagar").click()
    pagar_en_sandbox(p, True)
    p.esperar("pedido pagado tras el reintento", lambda t: expect(fila(p, pid)).to_contain_text("Pagado", timeout=t), "Pagado")
    p.captura("Pedido pagado despu\u00e9s del reintento")
    pagos = p.sql("Pagos del pedido", "SELECT id, estado, monto FROM payments.pagos WHERE pedido_id = %s ORDER BY creado", (pid,))
    estados = sorted(x["estado"] for x in pagos)
    p.verificar("un pago rechazado y uno aprobado", ["aprobado", "rechazado"], estados, estados == ["aprobado", "rechazado"])
    ped = p.sql("Pedido", "SELECT estado FROM orders.pedidos WHERE id = %s", (pid,))[0]
    p.verificar("pedido pagado en orders", "pagado", ped["estado"], ped["estado"] == "pagado")


def p04(p: Prueba, d):
    u, pg = d["cliente"], p.page
    entrar(p, u)
    agregar(p, "choco-5")
    ir_al_carrito(p, "transferencia")
    visibles = pedidos_visibles(p, u["user_id"])
    reservas = p.sql("Reservas activas de choco-5 antes", "SELECT count(*) AS n FROM inventory.reservas "
                     "WHERE producto_id = 'choco-5' AND estado <> 'liberada'")[0]["n"]
    estado = {"cortes": 0}

    def cortar(route):
        if route.request.method == "POST" and estado["cortes"] == 0:
            estado["cortes"] += 1
            resp = route.fetch()
            p._anotar("POST", route.request.url, resp.status, route.request.post_data, resp.headers, _cuerpo(resp.text()),
                      "servidor (respuesta descartada antes de llegar al navegador)")
            route.abort("connectionreset")
        else:
            route.continue_()

    pg.route("**/api/orders", cortar)
    confirmar(p)
    p.esperar("el navegador informa un error tras el corte",
              lambda t: expect(pg.locator("#checkoutMsg")).to_contain_text("No pudimos", timeout=t),
              "mensaje de error en el carrito", critico=False)
    p.notas.append("mensaje tras el corte: " + p.texto("#checkoutMsg"))
    p.captura("Mensaje que ve el cliente cuando se pierde la respuesta")
    confirmar(p)
    p.esperar("el reintento termina", lambda t: expect(pg.locator("#confirmMsg")).to_contain_text("pendiente de pago", timeout=t),
              "\u00abpendiente de pago\u00bb", critico=False)
    p.captura("Resultado del reintento")
    pg.unroute("**/api/orders")
    ids = [r["respuesta"]["order"]["id"] for r in p.red
           if r["ruta"] == "/api/orders" and r["estado"] == 201 and isinstance(r["respuesta"], dict) and "order" in r["respuesta"]]
    for pid in set(ids):
        correlacionar(p, pid)
    nuevos = pedidos_visibles(p, u["user_id"]) - visibles
    res = p.sql("Reservas activas de choco-5 despu\u00e9s", "SELECT count(*) AS n FROM inventory.reservas "
                "WHERE producto_id = 'choco-5' AND estado <> 'liberada'")[0]["n"] - reservas
    p.verificar("un solo pedido para el carrito", 1, f"{nuevos} pedido(s): {sorted(set(ids))}", nuevos == 1)
    p.verificar("una sola reserva de stock", 1, res, res == 1)


def p05(p: Prueba, d):
    pg = p.page
    p.detener("inventory")
    try:
        pg.goto(f"{p.entorno.gateway}/catalogo.php")
        p.esperar("el cat\u00e1logo termina de cargar",
                  lambda t: expect(pg.locator("#catalogStatus")).not_to_have_text(re.compile("Cargando"), timeout=t),
                  "estado distinto de \u00abCargando\u2026\u00bb")
        pg.wait_for_timeout(500)
        mensaje = p.texto("#catalogStatus")
        botones = pg.locator("#productGrid button[data-add-id]:not([disabled])").count()
        p.captura("Cat\u00e1logo con inventory detenido")
        api = next((r for r in p.red if r["ruta"].startswith("/api/products")), None)
        p.verificar("GET /api/products informa la ca\u00edda", 503, api and api["estado"], bool(api) and api["estado"] == 503)
        p.verificar("la interfaz informa que el cat\u00e1logo no est\u00e1 disponible", "mensaje de no disponible", mensaje,
                    bool(re.search(r"no (est|se pudo|pudimos)|disponible", mensaje, re.I)) and "Mostrando" not in mensaje)
        p.verificar("no hay productos comprables", 0, f"{botones} botones \u00abAgregar\u00bb activos", botones == 0)
    finally:
        p.levantar("inventory")
    pg.reload()
    p.esperar("cat\u00e1logo recuperado", lambda t: expect(pg.locator("#catalogStatus")).to_contain_text("Mostrando", timeout=t),
              "\u00abMostrando N de M producto(s)\u00bb")
    p.captura("Cat\u00e1logo despu\u00e9s de levantar inventory")
    ok = [r for r in p.red if r["ruta"].startswith("/api/products") and r["estado"] == 200]
    p.verificar("GET /api/products vuelve a 200", 200, ok[-1]["estado"] if ok else "sin 200", bool(ok))


def p06(p: Prueba, d):
    u, pg = d["cliente"], p.page
    entrar(p, u)
    agregar(p, "choco-7")
    ir_al_carrito(p, "transferencia")
    visibles = pedidos_visibles(p, u["user_id"])
    n0 = stock(p, "choco-7", "antes")
    p.detener("inventory")
    try:
        confirmar(p)
        p.esperar("mensaje comprensible", lambda t: expect(pg.locator("#checkoutMsg")).to_contain_text("stock", timeout=t),
                  "mensaje sobre la verificaci\u00f3n de stock", critico=False)
        p.notas.append("mensaje con inventory detenido: " + p.texto("#checkoutMsg"))
        p.captura("Confirmar con inventory detenido")
        ultimo = next((r for r in reversed(p.red) if r["ruta"] == "/api/orders"), None)
        p.verificar("POST /api/orders responde 503", 503, ultimo and ultimo["estado"], bool(ultimo) and ultimo["estado"] == 503)
        p.verificar("el carrito se conserva", 1, pg.evaluate("ChocoCart.getItems().length"),
                    pg.evaluate("ChocoCart.getItems().length") == 1)
        p.verificar("sin pedido visible durante el fallo", visibles, pedidos_visibles(p, u["user_id"]),
                    pedidos_visibles(p, u["user_id"]) == visibles)
        huerfanas = p.sql("Reservas de pedidos fallidos", "SELECT count(*) AS n FROM inventory.reservas r JOIN orders.pedidos o "
                          "ON o.id = r.pedido_id WHERE o.estado = 'fallido' AND r.estado <> 'liberada'")[0]["n"]
        p.verificar("sin stock apartado por el intento fallido", 0, huerfanas, huerfanas == 0)
    finally:
        p.levantar("inventory")
    confirmar(p)
    p.esperar("la compra se completa tras recuperar inventory",
              lambda t: expect(pg.locator("#confirmMsg")).to_contain_text("pendiente de pago", timeout=t), "\u00abpendiente de pago\u00bb")
    p.captura("Compra completada despu\u00e9s de levantar inventory")
    pid = pedido_creado(p)
    correlacionar(p, pid)
    p.verificar("un pedido nuevo tras recuperarse", visibles + 1, pedidos_visibles(p, u["user_id"]),
                pedidos_visibles(p, u["user_id"]) == visibles + 1)
    p.verificar("stock de choco-7 baja en 1", n0 - 1, stock(p, "choco-7", "despu\u00e9s"), stock(p, "choco-7", "control") == n0 - 1)


# --- RC2 mis pedidos y cancelacion

def _filas_ui(pg) -> dict:
    datos = {}
    for tr in pg.locator("#ordersTable tbody tr").all():
        celdas = [c.inner_text().strip() for c in tr.locator("td").all()]
        datos[int(tr.get_attribute("data-order-id"))] = celdas
    return datos


def p07(p: Prueba, d):
    pg = p.page
    entrar(p, d["ana"])
    p.esperar("Mis pedidos cargado", lambda t: pg.locator("#ordersTable tbody tr").first.wait_for(timeout=t), "filas visibles")
    p.captura("Mis pedidos de ana")
    gql = next((r for r in reversed(p.red) if r["ruta"] == "/api/graphql" and r["estado"] == 200), None)
    p.verificar("POST /api/graphql 200 sin errores", "200 sin errors", gql and (gql["estado"], (gql["respuesta"] or {}).get("errors")),
                bool(gql) and not (gql["respuesta"] or {}).get("errors"), critico=True)
    api = {x["id"]: x for x in gql["respuesta"]["data"]["misPedidos"]["pedidos"]}
    ui = _filas_ui(pg)
    bd = {f["id"]: f for f in p.sql("Pedidos visibles de ana", f"SELECT id, estado, total FROM orders.pedidos "
                                    f"WHERE user_id = 'USR-001' AND {VISIBLE}")}
    pagos = {f["id"]: f for f in p.sql("Pagos de ana", "SELECT id, pedido_id, estado FROM payments.pagos WHERE user_id = 'USR-001'")}
    p.verificar("mismos pedidos en pantalla, GraphQL y base", sorted(bd), sorted(ui), sorted(ui) == sorted(api) == sorted(bd))
    distintos = []
    for pid, celdas in ui.items():
        a, b = api.get(pid), bd.get(pid)
        if not a or not b:
            continue
        txt = " | ".join(celdas)
        if ESTADOS[b["estado"]] not in txt or a["estado"] != b["estado"]:
            distintos.append(f"#{pid} estado")
        if f"${b['total']:,}".replace(",", ".") not in txt:
            distintos.append(f"#{pid} total")
        pago = a.get("pago")
        if pago:
            fila_bd = pagos.get(pago["id"])
            coincide = fila_bd and (fila_bd["estado"] == pago["estado"] or
                                    (fila_bd["estado"] == "pendiente" and pago["estado"] == "anulado"))
            if not coincide or PAGOS[pago["estado"]] not in txt:
                distintos.append(f"#{pid} pago")
    p.verificar("estado, total y pago iguales en pantalla, contrato y base", "sin diferencias", distintos or "sin diferencias",
                not distintos)
    for pid in ui:
        correlacionar(p, pid)


def p08(p: Prueba, d):
    u, pg = d["cliente"], p.page
    entrar(p, u)
    st, cuerpo = p.api("POST", "/api/orders", {"items": [{"producto_id": "choco-2", "cantidad": 2}], "entrega": "retiro",
                                               "metodo_pago": "transferencia"})
    pid = (cuerpo or {}).get("order", {}).get("id")
    if st != 201:
        raise Fallo("no se pudo preparar el pedido a cancelar")
    p.api("POST", "/api/payments", {"pedido_id": pid})
    correlacionar(p, pid)
    n0 = stock(p, "choco-2", "con el pedido pendiente")
    pg.reload()
    f = fila(p, pid)
    p.esperar("pedido pendiente visible", lambda t: expect(f).to_contain_text("Pendiente de pago", timeout=t), "Pendiente de pago")
    p.captura(f"Pedido #{pid} pendiente antes de cancelar")
    f.locator("button", has_text="Cancelar").click()
    p.esperar("mensaje de cancelaci\u00f3n", lambda t: expect(pg.locator("#orderActionMsg")).to_contain_text("cancelado", timeout=t),
              f"\u00abPedido #{pid} cancelado\u00bb", critico=False)
    p.esperar("fila \u00abCancelado\u00bb", lambda t: expect(fila(p, pid)).to_contain_text("Cancelado", timeout=t), "Cancelado")
    p.esperar("pago \u00abAnulado\u00bb", lambda t: expect(fila(p, pid)).to_contain_text("Anulado", timeout=t), "Anulado", critico=False)
    pg.reload()
    p.esperar("persiste al recargar", lambda t: expect(fila(p, pid)).to_contain_text("Cancelado", timeout=t), "Cancelado", critico=False)
    p.captura(f"Pedido #{pid} cancelado tras recargar")
    ped = p.sql("Pedido", "SELECT estado FROM orders.pedidos WHERE id = %s", (pid,))[0]
    ev = p.sql("Eventos del pedido", "SELECT estado_anterior, estado_nuevo, actor FROM orders.pedido_eventos WHERE pedido_id = %s "
               "ORDER BY id", (pid,))
    res = p.sql("Reserva", "SELECT estado, cantidad FROM inventory.reservas WHERE pedido_id = %s", (pid,))
    pago = p.sql("Pagos", "SELECT estado FROM payments.pagos WHERE pedido_id = %s", (pid,))
    n1 = stock(p, "choco-2", "despu\u00e9s")
    p.verificar("pedido cancelado en orders", "cancelado", ped["estado"], ped["estado"] == "cancelado")
    p.verificar("evento de cancelaci\u00f3n registrado", "pendiente_pago \u2192 cancelado", [(e["estado_anterior"], e["estado_nuevo"]) for e in ev],
                any(e["estado_nuevo"] == "cancelado" for e in ev))
    p.verificar("reserva liberada", "liberada", [r["estado"] for r in res], all(r["estado"] == "liberada" for r in res) and res)
    p.verificar("stock devuelto", n0 + 2, n1, n1 == n0 + 2)
    p.verificar("pago anulado", "anulado", [x["estado"] for x in pago], pago and all(x["estado"] == "anulado" for x in pago))


def p09(p: Prueba, d):
    entrar(p, d["ana"])
    antes = p.sql("Pedidos 1001 y 1002 antes", "SELECT id, user_id, estado, actualizado FROM orders.pedidos WHERE id IN (1001, 1002) ORDER BY id")
    st, cuerpo = p.api("GET", "/api/orders/1002")
    p.verificar("leer pedido ajeno: 404 sin datos", "404 sin order", (st, cuerpo), st == 404 and "order" not in (cuerpo or {}))
    st, cuerpo = p.api("POST", "/api/orders/1002/cancel")
    p.verificar("cancelar pedido ajeno: 404", 404, st, st == 404)
    st, cuerpo = p.api("POST", "/api/graphql", {"query": "query { pedido(id: 1002) { id estado total } }"})
    p.verificar("GraphQL pedido ajeno: null", "data.pedido = null", cuerpo,
                st == 200 and (cuerpo or {}).get("data", {}).get("pedido") is None)
    st, cuerpo = p.api("POST", "/api/orders/1001/cancel")
    p.verificar("cancelar pedido pagado: 409", 409, (st, (cuerpo or {}).get("detail")), st == 409)
    despues = p.sql("Pedidos 1001 y 1002 despu\u00e9s", "SELECT id, user_id, estado, actualizado FROM orders.pedidos WHERE id IN (1001, 1002) ORDER BY id")
    p.verificar("sin cambios en la base", antes, despues, antes == despues)
    p.captura("Sesi\u00f3n de ana durante los intentos (la pantalla no ofrece esas acciones)")


def p10(p: Prueba, d):
    pg = p.page
    entrar(p, d["ana"])
    p.detener("payments")
    try:
        pg.reload()
        p.esperar("Mis pedidos cargado", lambda t: pg.locator("#ordersTable tbody tr").first.wait_for(timeout=t), "filas visibles")
        aviso = p.texto("#ordersMsg")
        p.captura("Mis pedidos con payments detenido")
        gql = next((r for r in reversed(p.red) if r["ruta"] == "/api/graphql"), None)
        errores = (gql and (gql["respuesta"] or {}).get("errors")) or []
        p.verificar("GraphQL entrega datos parciales con errors", "200 con errors", gql and (gql["estado"], len(errores)),
                    bool(gql) and gql["estado"] == 200 and len(errores) > 0)
        p.verificar("la interfaz advierte datos incompletos", "aviso visible", aviso or "sin aviso",
                    bool(re.search(r"no se pudieron cargar", aviso, re.I)))
        p.verificar("los pedidos se siguen mostrando", ">= 1 fila", len(_filas_ui(pg)), len(_filas_ui(pg)) >= 1)
    finally:
        p.levantar("payments")
    pg.reload()
    p.esperar("pagos visibles otra vez", lambda t: expect(fila(p, 1001)).to_contain_text("Aprobado", timeout=t), "\u00abAprobado\u00bb en #1001")
    p.verificar("sin aviso tras recuperarse", "sin aviso", p.texto("#ordersMsg") or "sin aviso", not p.texto("#ordersMsg"))
    p.captura("Mis pedidos despu\u00e9s de levantar payments")


def p11(p: Prueba, d):
    entrar(p, d["ana"])
    alias = " ".join(f"a{i}: misPedidos(tamano: 1) {{ total }}" for i in range(12))
    st, cuerpo = p.api("POST", "/api/graphql", {"query": f"query {{ {alias} }}"})
    datos = (cuerpo or {}).get("data")
    p.verificar("consulta con 12 alias rechazada", "errors y sin datos", (st, (cuerpo or {}).get("errors")),
                bool((cuerpo or {}).get("errors")) and not datos)
    st, cuerpo = p.api("POST", "/api/graphql", {"query": "query { pedidosAdmin(tamano: 5) { total } }"})
    p.verificar("pedidosAdmin rechazado para el rol user", "errors y sin datos", (st, (cuerpo or {}).get("errors")),
                bool((cuerpo or {}).get("errors")) and not ((cuerpo or {}).get("data") or {}).get("pedidosAdmin"))


# --- RC3 perfil y acceso protegido

def _perfil_bd(p: Prueba, uid: str, cuando: str) -> dict:
    return p.sql(f"Perfil en clients ({cuando})", "SELECT nombre, email, telefono, direccion, comuna FROM clients.clientes "
                 "WHERE user_id = %s", (uid,))[0]


def _abrir_datos(p: Prueba, u: dict, pagina=None):
    pg = pagina or p.page
    entrar(p, u, pg)
    p.esperar("Mis datos cargado", lambda t: expect(pg.locator("#pCorreo")).not_to_have_value("", timeout=t), "correo precargado")


def p12(p: Prueba, d):
    u, pg = d["perfil"], p.page
    _abrir_datos(p, u)
    nuevo = {"pTelefono": "+56977776666", "pDireccion": "Los Aromos 45, depto 12", "pComuna": "\u00d1u\u00f1oa"}
    for k, v in nuevo.items():
        pg.fill(f"#{k}", v)
    pg.click("#profileBtn")
    p.esperar("\u00abDatos guardados.\u00bb", lambda t: expect(pg.locator("#profileMsg")).to_have_text("Datos guardados.", timeout=t),
              "Datos guardados.")
    p.captura("Mis datos guardados")
    pg.reload()
    p.esperar("persiste al recargar", lambda t: expect(pg.locator("#pComuna")).to_have_value("\u00d1u\u00f1oa", timeout=t), "\u00d1u\u00f1oa",
              critico=False)
    ctx, otra = nuevo_contexto(p)
    try:
        _abrir_datos(p, u, otra)
        valores = {k: otra.input_value(f"#{k}") for k in nuevo}
        p.verificar("persiste en una sesi\u00f3n nueva", nuevo, valores, valores == nuevo)
        p.captura("Sesi\u00f3n nueva con los datos guardados", otra)
    finally:
        ctx.close()
    bd = _perfil_bd(p, u["user_id"], "despu\u00e9s")
    p.verificar("clients guarda los valores", nuevo, {"pTelefono": bd["telefono"], "pDireccion": bd["direccion"], "pComuna": bd["comuna"]},
                (bd["telefono"], bd["direccion"], bd["comuna"]) == tuple(nuevo.values()))


def p13(p: Prueba, d):
    u, pg = d["perfil"], p.page
    _abrir_datos(p, u)
    antes = _perfil_bd(p, u["user_id"], "antes")
    pg.fill("#pCorreo", "ernesto@example.com")
    pg.click("#profileBtn")
    p.esperar("mensaje de error", lambda t: expect(pg.locator("#profileMsg")).not_to_have_text(re.compile(r"^$|Datos guardados"), timeout=t),
              "mensaje distinto de \u00abDatos guardados.\u00bb", critico=False)
    msg = p.texto("#profileMsg")
    p.captura("Correo de otro cliente rechazado")
    ultimo = next((r for r in reversed(p.red) if r["ruta"] == "/api/clients/me" and r["metodo"] == "PUT"), None)
    p.verificar("PUT /api/clients/me responde 409", 409, ultimo and ultimo["estado"], bool(ultimo) and ultimo["estado"] == 409)
    p.verificar("mensaje comprensible", "menciona el correo", msg, bool(re.search(r"correo|email", msg, re.I)))
    p.verificar("perfil sin cambios", antes, _perfil_bd(p, u["user_id"], "despu\u00e9s"), _perfil_bd(p, u["user_id"], "control") == antes)


def p14(p: Prueba, d):
    u, pg = d["perfil"], p.page
    _abrir_datos(p, u)
    antes = _perfil_bd(p, u["user_id"], "antes")
    p.sql("Preparaci\u00f3n: vencer las sesiones del usuario", "UPDATE auth.sesiones SET expira = 0 WHERE user_id = %s", (u["user_id"],))
    p.notas.append("preparaci\u00f3n del fallo: sesiones del usuario vencidas en la base (expira = 0)")
    pg.fill("#pTelefono", "+56900001111")
    pg.click("#profileBtn")
    pg.wait_for_timeout(1500)
    pide_login = pg.locator("#loginSection").is_visible()
    msg = p.texto("#profileMsg") or p.texto("#loginMsg")
    p.captura("Guardar con la sesi\u00f3n vencida")
    ultimo = next((r for r in reversed(p.red) if r["ruta"] == "/api/clients/me" and r["metodo"] == "PUT"), None)
    p.verificar("PUT /api/clients/me responde 401", 401, ultimo and ultimo["estado"], bool(ultimo) and ultimo["estado"] == 401)
    p.verificar("la cuenta pide iniciar sesi\u00f3n", "formulario de inicio de sesi\u00f3n visible",
                f"formulario visible={pide_login}; mensaje={msg!r}", pide_login)
    p.verificar("datos sin cambios", antes, _perfil_bd(p, u["user_id"], "despu\u00e9s"), _perfil_bd(p, u["user_id"], "control") == antes)
    ctx, anon = nuevo_contexto(p)
    try:
        anon.goto(f"{p.entorno.gateway}/cuenta.php")
        p.esperar("sin sesi\u00f3n se pide iniciar sesi\u00f3n", lambda t: anon.locator("#loginSection").wait_for(timeout=t),
                  "#loginSection visible", critico=False)
        st, _ = p.api("GET", "/api/clients/me", None, ctx)
        p.verificar("GET /api/clients/me sin sesi\u00f3n: 401", 401, st, st == 401)
        p.captura("Cuenta sin sesi\u00f3n", anon)
    finally:
        ctx.close()


def p15(p: Prueba, d):
    pg = p.page
    entrar(p, d["ana"])
    ocultas = not pg.locator("#adminSection").is_visible() and not pg.locator("#adminOrdersSection").is_visible()
    p.verificar("sin secciones de administraci\u00f3n", "ocultas", "ocultas" if ocultas else "visibles", ocultas)
    p.captura("Mi cuenta de un cliente sin administraci\u00f3n")
    antes = p.sql("Pedido 1003 antes", "SELECT estado, actualizado FROM orders.pedidos WHERE id = 1003")
    st, _ = p.api("GET", "/api/admin/orders")
    p.verificar("GET /api/admin/orders: 403", 403, st, st == 403)
    st, _ = p.api("PATCH", "/api/admin/orders/1003/estado", {"estado": "en_preparacion", "motivo": "prueba"})
    p.verificar("PATCH estado de 1003: 403", 403, st, st == 403)
    despues = p.sql("Pedido 1003 despu\u00e9s", "SELECT estado, actualizado FROM orders.pedidos WHERE id = 1003")
    p.verificar("1003 sin cambios", antes, despues, antes == despues)


def p16(p: Prueba, d):
    u, pg = d["perfil"], p.page
    _abrir_datos(p, u)
    p.detener("clients")
    try:
        pg.fill("#pTelefono", "+56955554444")
        pg.click("#profileBtn")
        p.esperar("mensaje de error", lambda t: expect(pg.locator("#profileMsg")).not_to_have_text(re.compile(r"^$"), timeout=t),
                  "mensaje visible", critico=False)
        msg = p.texto("#profileMsg")
        p.captura("Guardar con clients detenido")
        ultimo = next((r for r in reversed(p.red) if r["ruta"] == "/api/clients/me" and r["metodo"] == "PUT"), None)
        p.verificar("PUT /api/clients/me responde 503", 503, ultimo and ultimo["estado"], bool(ultimo) and ultimo["estado"] == 503)
        p.verificar("mensaje comprensible", "explica que no se pudo guardar", msg,
                    bool(msg) and msg != "Datos guardados." and "Traceback" not in msg)
        p.verificar("lo escrito se conserva", "+56955554444", pg.input_value("#pTelefono"), pg.input_value("#pTelefono") == "+56955554444")
    finally:
        p.levantar("clients")
    pg.click("#profileBtn")
    p.esperar("guardar funciona al volver clients",
              lambda t: expect(pg.locator("#profileMsg")).to_have_text("Datos guardados.", timeout=t), "Datos guardados.")
    p.captura("Guardado despu\u00e9s de levantar clients")
    bd = _perfil_bd(p, u["user_id"], "despu\u00e9s")
    p.verificar("clients guarda el tel\u00e9fono", "+56955554444", bd["telefono"], bd["telefono"] == "+56955554444")


# --- transversal: interfaz responsiva

PANTALLAS = [
    ("Inicio", "/index.php", None),
    ("Cat\u00e1logo", "/catalogo.php", "#productGrid button[data-add-id]"),
    ("Detalle de producto", "/producto.php?id=choco-1", "text=Agregar al carrito"),
    ("Carrito con sesi\u00f3n", "/carrito.php", "#confirmarBtn"),
    ("Mi cuenta: pedidos y datos", "/cuenta.php", "#ordersTable tbody tr"),
]


def p17(p: Prueba, d):
    pg = p.page
    entrar(p, d["ana"])
    pg.goto(f"{p.entorno.gateway}/producto.php?id=choco-1")
    pg.get_by_text("Agregar al carrito").click()
    for nombre, ruta, accion in PANTALLAS:
        pg.goto(p.entorno.gateway + ruta)
        pg.wait_for_load_state("networkidle")
        # En movil innerWidth crece con el contenido: se compara con el ancho configurado del viewport.
        ancho = [pg.evaluate("document.documentElement.scrollWidth"), pg.viewport_size["width"]]
        p.verificar(f"{nombre}: sin desplazamiento horizontal de la p\u00e1gina", f"ancho del documento <= {ancho[1]} px",
                    f"{ancho[0]} px", ancho[0] <= ancho[1] + 1)
        if accion:
            loc = pg.locator(accion).first
            visible = loc.count() > 0 and loc.is_visible() and loc.is_enabled()
            p.verificar(f"{nombre}: acci\u00f3n principal visible y usable", accion, "visible" if visible else "no visible", visible)
        p.captura(f"{nombre} en {p.dimensiones['descripcion']}")


# --- flujos no criticos desde el frontend (protocolo 1.2)

ERNESTO = {"username": "ernesto", "clave": "admin123", "user_id": "USR-003"}


def _numero(texto: str):
    m = re.search(r"N\u00b0\s*(\d+)", texto)
    return int(m.group(1)) if m else None


def p19(p: Prueba, d):
    pg = p.page
    pg.goto(f"{p.entorno.gateway}/index.php")
    pg.fill("#nombre", "Cliente Cotizaci\u00f3n")
    pg.fill("#correo", "cotiza@example.com")
    pg.fill("#telefono", "+56944445555")
    pg.fill("#fecha", "2027-03-15")
    pg.fill("#cantidad", "40 unidades")
    pg.fill("#detalles", "Cupcakes de chocolate para un cumplea\u00f1os infantil, con mensaje.")
    pg.locator("#quoteForm button[type=submit]").click()
    p.esperar("cotizaci\u00f3n recibida", lambda t: expect(pg.locator("#quoteMsg")).to_contain_text("Recibimos tu solicitud", timeout=t),
              "\u00abRecibimos tu solicitud N\u00b0 \u2026\u00bb")
    cot = _numero(p.texto("#quoteMsg"))
    p.captura("Cotizaci\u00f3n enviada sin sesi\u00f3n")
    pg.goto(f"{p.entorno.gateway}/empresa.php")
    pg.fill("#emailContacto", "contacto@example.com")
    pg.fill("#comentarios", "Quisiera saber si hacen despachos a regiones.")
    pg.locator("#contactUsForm button[type=submit]").click()
    p.esperar("mensaje recibido", lambda t: expect(pg.locator("#contactUsMsg")).to_contain_text("lleg", timeout=t),
              "\u00abTu mensaje N\u00b0 \u2026 lleg\u00f3\u00bb")
    con = _numero(p.texto("#contactUsMsg"))
    p.captura("Mensaje de contacto enviado")
    filas = p.sql("Solicitudes en clients", "SELECT id, tipo, email, estado FROM clients.solicitudes WHERE id IN (%s, %s) ORDER BY id",
                  (cot or 0, con or 0))
    p.verificar("ambas solicitudes quedan en clients", "cotizacion y contacto, nuevas",
                [(f["tipo"], f["estado"]) for f in filas], sorted(f["tipo"] for f in filas) == ["contacto", "cotizacion"])
    ctx, admin = nuevo_contexto(p)
    try:
        entrar(p, ERNESTO, admin)
        fila_cot = admin.locator(f'#adminRequestsTable tr[data-request-id="{cot}"]')
        p.esperar("el admin ve la cotizaci\u00f3n", lambda t: expect(fila_cot).to_contain_text("Nueva", timeout=t), "fila \u00abNueva\u00bb")
        p.verificar("el admin ve el mensaje de contacto", "fila visible",
                    admin.locator(f'#adminRequestsTable tr[data-request-id="{con}"]').count(),
                    admin.locator(f'#adminRequestsTable tr[data-request-id="{con}"]').count() == 1)
        fila_cot.locator("button", has_text="Marcar respondida").click()
        p.esperar("marcada respondida", lambda t: expect(admin.locator(f'#adminRequestsTable tr[data-request-id="{cot}"]'))
                  .to_contain_text("Respondida", timeout=t), "Respondida")
        p.captura("Solicitudes en la cuenta del administrador", admin)
    finally:
        ctx.close()
    estado = p.sql("Estado de la cotizaci\u00f3n", "SELECT estado FROM clients.solicitudes WHERE id = %s", (cot or 0,))
    p.verificar("clients guarda \u00abrespondida\u00bb", "respondida", estado, bool(estado) and estado[0]["estado"] == "respondida")


def p20(p: Prueba, d):
    pg = p.page
    entrar(p, d["cliente"])
    st, cuerpo = p.api("POST", "/api/orders", {"items": [{"producto_id": "choco-3", "cantidad": 1}], "entrega": "retiro",
                                               "metodo_pago": "transferencia"})
    pid = (cuerpo or {}).get("order", {}).get("id")
    if st != 201:
        raise Fallo("no se pudo preparar el pedido por transferencia")
    p.api("POST", "/api/payments", {"pedido_id": pid})
    correlacionar(p, pid)
    ctx, admin = nuevo_contexto(p)
    try:
        entrar(p, ERNESTO, admin)
        f = admin.locator(f'#adminOrdersTable tr[data-admin-order-id="{pid}"]')
        p.esperar("pedido en Gesti\u00f3n de pedidos", lambda t: f.locator("button", has_text="Confirmar transferencia").wait_for(timeout=t),
                  "bot\u00f3n \u00abConfirmar transferencia\u00bb")
        f.locator("button", has_text="Confirmar transferencia").click()
        p.esperar("transferencia confirmada", lambda t: expect(admin.locator("#adminOrdersMsg")).to_contain_text("Transferencia confirmada", timeout=t),
                  "\u00abTransferencia confirmada\u2026\u00bb", critico=False)
        p.esperar("bot\u00f3n Preparar", lambda t: f.locator("button", has_text="Preparar").wait_for(timeout=t), "\u00abPreparar\u00bb")
        f.locator("button", has_text="Preparar").click()
        p.esperar("pedido en preparaci\u00f3n", lambda t: expect(f).to_contain_text("En preparaci\u00f3n", timeout=t), "En preparaci\u00f3n")
        p.captura("Gesti\u00f3n de pedidos del administrador", admin)
        st, _ = p.api("PATCH", f"/api/admin/orders/{pid}/estado", {"estado": "entregado", "motivo": "salto inv\u00e1lido"}, ctx)
        p.verificar("transici\u00f3n inv\u00e1lida rechazada", 409, st, st == 409)
    finally:
        ctx.close()
    ped = p.sql("Pedido", "SELECT estado FROM orders.pedidos WHERE id = %s", (pid,))[0]
    pago = p.sql("Pago", "SELECT estado FROM payments.pagos WHERE pedido_id = %s", (pid,))
    ev = p.sql("Eventos", "SELECT estado_nuevo, actor FROM orders.pedido_eventos WHERE pedido_id = %s ORDER BY id", (pid,))
    p.verificar("pedido en_preparacion en orders", "en_preparacion", ped["estado"], ped["estado"] == "en_preparacion")
    p.verificar("pago aprobado en payments", "aprobado", [x["estado"] for x in pago], [x["estado"] for x in pago] == ["aprobado"])
    p.verificar("eventos registrados con el actor", "pendiente_pago \u2192 pagado \u2192 en_preparacion",
                [e["estado_nuevo"] for e in ev], [e["estado_nuevo"] for e in ev] == ["pendiente_pago", "pagado", "en_preparacion"])


def p21(p: Prueba, d):
    pg = p.page
    nombre = f"Bombones prueba {p.ej.run} {p.viewport}"
    entrar(p, ERNESTO)
    pg.click("#toggleProductForm")
    pg.fill("#pfNombre", nombre)
    pg.fill("#pfCategoria", "Bombones")
    pg.fill("#pfPrecio", "7900")
    pg.fill("#pfStock", "12")
    pg.fill("#pfDescripcion", "Caja de 12 bombones rellenos de manjar y frambuesa.")
    pg.set_input_files("#pfImagenes", str(p.entorno.raiz_frontend / "img" / "logo.png"))
    pg.click("#pfGuardar")
    p.esperar("producto agregado", lambda t: expect(pg.locator("#adminMsg")).to_contain_text("Producto agregado", timeout=t),
              "\u00abProducto agregado: \u2026\u00bb")
    m = re.search(r"\((choco-[\w-]+)\)", p.texto("#adminMsg"))
    pid = m.group(1) if m else None
    p.captura("Producto agregado por el administrador")
    bd = p.sql("Producto creado", "SELECT id, nombre, precio, stock, activo FROM inventory.productos WHERE id = %s", (pid or "",))
    img = p.sql("Im\u00e1genes del producto", "SELECT count(*) AS n FROM inventory.imagenes WHERE producto_id = %s", (pid or "",))[0]["n"]
    p.verificar("inventory guarda el producto con su imagen", "precio 7900, stock 12, 1 imagen",
                (bd and (bd[0]["precio"], bd[0]["stock"]), img), bool(bd) and (bd[0]["precio"], bd[0]["stock"], img) == (7900, 12, 1))
    ctx, anon = nuevo_contexto(p)
    try:
        anon.goto(f"{p.entorno.gateway}/producto.php?id={pid}")
        p.esperar("visible para un visitante", lambda t: expect(anon.locator("#productRoot")).to_contain_text(nombre, timeout=t), nombre)
        st, _ = p.api("POST", "/api/products", {"nombre": "x"}, ctx)
        p.verificar("un visitante no puede crear productos", "401 o 403", st, st in (401, 403))
    finally:
        ctx.close()
    fila_p = pg.locator(f'#productsTable tr[data-product-id="{pid}"]')
    fila_p.locator("button", has_text="Editar").click()
    pg.fill("#pfPrecio", "8200")
    pg.click("#pfGuardar")
    p.esperar("producto actualizado", lambda t: expect(pg.locator("#adminMsg")).to_contain_text("Producto actualizado", timeout=t),
              "\u00abProducto actualizado\u00bb")
    pg.locator(f'#productsTable tr[data-product-id="{pid}"]').locator("button", has_text="Eliminar").click()
    p.esperar("producto eliminado", lambda t: expect(pg.locator("#adminMsg")).to_contain_text("Producto eliminado", timeout=t),
              "\u00abProducto eliminado\u00bb")
    final = p.sql("Producto al final", "SELECT precio, activo FROM inventory.productos WHERE id = %s", (pid or "",))
    p.verificar("precio editado y baja l\u00f3gica", "precio 8200, activo 0", final,
                bool(final) and (final[0]["precio"], final[0]["activo"]) == (8200, 0))


def p22(p: Prueba, d):
    pg = p.page
    bd = p.sql("Producto en inventory", "SELECT nombre, precio, stock FROM inventory.productos WHERE id = 'choco-3'")[0]
    pg.goto(f"{p.entorno.gateway}/producto.php?id=choco-3")
    p.esperar("detalle cargado", lambda t: expect(pg.locator("#productRoot")).to_contain_text(bd["nombre"], timeout=t), bd["nombre"])
    precio = f"${bd['precio']:,}".replace(",", ".")
    texto = pg.locator("#productRoot").inner_text()
    p.verificar("precio de inventory en la pantalla", precio, "presente" if precio in texto else "ausente", precio in texto)
    p.captura("Detalle de producto")
    pg.get_by_text("Agregar al carrito").click()
    item = pg.evaluate("ChocoCart.getItems()[0]")
    p.verificar("el carrito guarda el precio y el stock de inventory", (bd["precio"], bd["stock"]),
                (item.get("precio"), item.get("stock")), (item.get("precio"), item.get("stock")) == (bd["precio"], bd["stock"]))


def p18_manual(p, d):
    raise NotImplementedError("P18 es manual")


CASOS = {f"P{i:02d}": f for i, f in enumerate([p01, p02, p03, p04, p05, p06, p07, p08, p09, p10, p11, p12, p13, p14, p15, p16, p17, p18_manual, p19, p20, p21, p22], 1)}
CASOS.pop("P18")
