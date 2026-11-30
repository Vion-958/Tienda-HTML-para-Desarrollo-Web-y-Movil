"""Protocolo de validacion de la Evaluacion 3: flujos, recorridos criticos, criterios y fichas de prueba.
Version del protocolo: se cambia PROTOCOLO_VERSION y se anota en CAMBIOS_PROTOCOLO."""

PROTOCOLO_VERSION = "1.0"
CAMBIOS_PROTOCOLO = [
    ("1.0", "2026-11-29", "Versi\u00f3n inicial (P01\u2013P17), definida antes de la primera ejecuci\u00f3n (RUN01).", "\u2014"),
    ("1.1", "2026-11-29", "Se agrega P18/CA18 por el incremento I07 (Webpay Plus). No cambia criterios ni pruebas existentes.",
     "Ninguna: P01\u2013P17 no dependen del cambio; P18 se ejecuta por primera vez."),
    ("1.2", "2026-11-29", "Se agregan P19\u2013P22 (CA19\u2013CA22) para llevar al frontend los flujos no cr\u00edticos que solo ten\u00edan "
     "pruebas automatizadas de API. No cambia criterios existentes.",
     "P19\u2013P22 se ejecutan sobre v3.0 (RUN03) para tener su l\u00ednea base y luego sobre v3.1."),
]

# Inventario de flujos del caso (Etapa 1).
FLUJOS = [
    dict(id="F01", requisito="R01", objetivo="Consultar el cat\u00e1logo y filtrarlo", rol="Visitante",
         pantalla="P01 Cat\u00e1logo", servicios="Navegador \u2192 API Gateway (HTTP/JSON, S01, S03) \u2192 inventory",
         datos="Lectura de productos, tags e im\u00e1genes", criticidad="Alta",
         justificacion="Es la entrada de toda compra; si muestra precios o stock que no son los reales, el cliente compra con informaci\u00f3n falsa.",
         estado="Integrado con la API; con inventory ca\u00eddo usa un respaldo local", responsable="Vicente Ortega",
         dependencia="Ninguna externa", criterio="CA05", recorrido="RC1"),
    dict(id="F02", requisito="R02", objetivo="Ver el detalle de un producto", rol="Visitante",
         pantalla="P02 Producto", servicios="Navegador \u2192 API Gateway (S02, S03) \u2192 inventory",
         datos="Lectura de un producto", criticidad="Media",
         justificacion="Informa al\u00e9rgenos y stock; un error confunde, pero no altera datos.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="Regresi\u00f3n N08",
         recorrido="\u2014"),
    dict(id="F03", requisito="R05", objetivo="Crear una cuenta, iniciar y cerrar sesi\u00f3n", rol="Visitante / Cliente",
         pantalla="P04 Cuenta", servicios="Navegador \u2192 API Gateway (A01\u2013A04) \u2192 Auth Service; clients (S14)",
         datos="Usuarios, sesiones, perfil", criticidad="Alta",
         justificacion="Controla el acceso a datos personales y pedidos.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="CA14, CA15",
         recorrido="RC3"),
    dict(id="F04", requisito="R03", objetivo="Confirmar un pedido desde el carrito", rol="Cliente",
         pantalla="P03 Carrito", servicios="Navegador \u2192 API Gateway (S14, S07) \u2192 clients, orders \u2192 inventory",
         datos="Pedido, \u00edtems, reserva de stock, perfil", criticidad="Alta",
         justificacion="Cambia stock y crea obligaciones de pago; un duplicado o una reserva perdida afecta al cliente y al inventario.",
         estado="Integrado; sin protecci\u00f3n ante reintentos", responsable="Vicente Ortega", dependencia="Ninguna externa",
         criterio="CA01, CA02, CA04, CA06", recorrido="RC1"),
    dict(id="F05", requisito="R04", objetivo="Pagar con tarjeta", rol="Cliente",
         pantalla="P03 Carrito \u2192 SandboxPay \u2192 P04 Cuenta",
         servicios="API Gateway (S16) \u2192 payments \u2192 pasarela sandbox; aviso firmado (S17) \u2192 payments \u2192 orders",
         datos="Pago, estado del pedido", criticidad="Alta",
         justificacion="Un pago aprobado que no marca el pedido, o un pedido marcado sin pago, es una p\u00e9rdida directa.",
         estado="Integrado con sandbox", responsable="Vicente Ortega",
         dependencia="Pasarela de pago: sandbox local (simula el contrato, no un proveedor real)", criterio="CA01, CA03",
         recorrido="RC1"),
    dict(id="F06", requisito="R04", objetivo="Pagar por transferencia", rol="Cliente", pantalla="P03 Carrito",
         servicios="API Gateway (S16) \u2192 payments", datos="Pago pendiente", criticidad="Media",
         justificacion="Deja el pedido pendiente hasta que el admin confirme.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa",
         criterio="CA04, CA08", recorrido="RC1"),
    dict(id="F07", requisito="R07", objetivo="Ver mis pedidos con su estado y pago", rol="Cliente",
         pantalla="P04 Cuenta \u2192 Mis pedidos",
         servicios="API Gateway (S19) \u2192 GraphQL Gateway \u2192 orders, payments, inventory, clients",
         datos="Lectura agregada", criticidad="Alta",
         justificacion="Es donde el cliente comprueba su compra; un estado falso genera reclamos o pagos dobles.",
         estado="Integrado (GraphQL)", responsable="Vicente Ortega", dependencia="Ninguna externa",
         criterio="CA07, CA10, CA11", recorrido="RC2"),
    dict(id="F08", requisito="R07", objetivo="Cancelar un pedido pendiente", rol="Cliente",
         pantalla="P04 Cuenta \u2192 Mis pedidos", servicios="API Gateway (S10) \u2192 orders \u2192 inventory, payments",
         datos="Estado del pedido, stock, pago", criticidad="Alta",
         justificacion="Debe devolver el stock y anular el pago; si falla, el inventario queda bloqueado.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="CA08, CA09",
         recorrido="RC2"),
    dict(id="F09", requisito="R06", objetivo="Ver y editar mis datos", rol="Cliente", pantalla="P04 Cuenta \u2192 Mis datos",
         servicios="API Gateway (S13, S14) \u2192 clients", datos="Perfil (nombre, correo, tel\u00e9fono, direcci\u00f3n)",
         criticidad="Media",
         justificacion="Datos personales; una escritura indebida expone o corrompe la direcci\u00f3n de despacho.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa",
         criterio="CA12, CA13, CA16", recorrido="RC3"),
    dict(id="F10", requisito="R08", objetivo="Solicitar una cotizaci\u00f3n", rol="Visitante / Cliente",
         pantalla="P05 Pedidos Especiales", servicios="API Gateway (S20) \u2192 clients", datos="Solicitud",
         criticidad="Baja", justificacion="Un fallo retrasa una venta, sin p\u00e9rdida de dinero ni de datos.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="Regresi\u00f3n F09",
         recorrido="\u2014"),
    dict(id="F11", requisito="R09", objetivo="Enviar un mensaje de contacto", rol="Visitante / Cliente",
         pantalla="P06 Sobre Nosotros", servicios="API Gateway (S20) \u2192 clients", datos="Solicitud",
         criticidad="Baja", justificacion="Igual que F10.", estado="Integrado", responsable="Vicente Ortega",
         dependencia="Ninguna externa", criterio="Regresi\u00f3n F09", recorrido="\u2014"),
    dict(id="F12", requisito="R10", objetivo="Administrar productos con im\u00e1genes", rol="Administrador",
         pantalla="P04 Cuenta (admin)", servicios="API Gateway (S04\u2013S06) \u2192 inventory", datos="Productos e im\u00e1genes",
         criticidad="Media", justificacion="Cambia lo que ven todos los clientes; est\u00e1 limitado al rol admin.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="Regresi\u00f3n N04, F08",
         recorrido="\u2014"),
    dict(id="F13", requisito="R11", objetivo="Gestionar el estado de los pedidos", rol="Administrador",
         pantalla="P04 Cuenta (admin)", servicios="API Gateway (S11, S12, S19) \u2192 orders, GraphQL",
         datos="Estado de pedidos", criticidad="Alta",
         justificacion="Un cambio de estado indebido despacha pedidos sin pagar.",
         estado="Integrado", responsable="Vicente Ortega", dependencia="Ninguna externa",
         criterio="CA15 (rechazo de rol); regresi\u00f3n N04, F05", recorrido="RC3 (solo control de rol)"),
    dict(id="F14", requisito="R11", objetivo="Confirmar una transferencia", rol="Administrador",
         pantalla="P04 Cuenta (admin)", servicios="API Gateway (S18) \u2192 payments \u2192 orders", datos="Pago y pedido",
         criticidad="Alta", justificacion="Marca un pedido como pagado.", estado="Integrado",
         responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="Regresi\u00f3n N04, F05", recorrido="\u2014"),
    dict(id="F15", requisito="R12", objetivo="Revisar solicitudes de clientes", rol="Administrador",
         pantalla="P04 Cuenta (admin)", servicios="API Gateway (S21, S22) \u2192 clients", datos="Solicitudes",
         criticidad="Baja", justificacion="Afecta la atenci\u00f3n, no datos cr\u00edticos.", estado="Integrado",
         responsable="Vicente Ortega", dependencia="Ninguna externa", criterio="Regresi\u00f3n F09", recorrido="\u2014"),
    dict(id="F16", requisito="R04", objetivo="Recibir el aviso del proveedor de pagos", rol="Proveedor (sistema)",
         pantalla="\u2014 (servidor a servidor)", servicios="Pasarela sandbox \u2192 API Gateway (S17, firma HMAC) \u2192 payments \u2192 orders",
         datos="Pago y pedido", criticidad="Alta",
         justificacion="Es lo \u00fanico que puede marcar un pago con tarjeta como aprobado.",
         estado="Integrado con sandbox", responsable="Vicente Ortega",
         dependencia="Pasarela sandbox local (doble del proveedor)", criterio="CA01, CA03; regresi\u00f3n F01, V07",
         recorrido="RC1"),
]

# Recorridos criticos (Etapa 1, paso 3).
RECORRIDOS = [
    dict(id="RC1", nombre="Comprar y pagar", flujos="F01, F04, F05, F06, F16",
         cubre="Lectura (cat\u00e1logo), cambio persistente (pedido, stock, pago), acceso protegido (sesi\u00f3n)",
         servicios="inventory, orders, clients, payments, pasarela sandbox",
         motivo="Es el flujo que genera ingresos y el \u00fanico que cambia stock y dinero a la vez."),
    dict(id="RC2", nombre="Mis pedidos y cancelaci\u00f3n", flujos="F07, F08",
         cubre="Lectura agregada (GraphQL), cambio de estado, acceso a recurso ajeno",
         servicios="GraphQL Gateway, orders, payments, inventory, clients",
         motivo="El cliente decide con esta pantalla si pagar o cancelar; un dato incompleto presentado como completo lleva a errores."),
    dict(id="RC3", nombre="Perfil y acceso protegido", flujos="F03, F09, F13 (rol)",
         cubre="Acceso protegido, sesi\u00f3n expirada, rol sin permiso, cambio persistente de datos personales",
         servicios="Auth Service, clients, orders (control de rol)",
         motivo="Protege datos personales y operaciones de administraci\u00f3n."),
]

# Componentes y su tipo (Etapa 1, paso 4).
COMPONENTES = [
    ("Sitio PHP (frontend)", "Real", "Contenedor sitio (php:8.3-cli) o php -S"),
    ("API Gateway", "Real", "FastAPI propio"),
    ("Auth Service", "Real", "FastAPI propio"),
    ("Administrador de secretos", "Real en E2 (HashiCorp Vault 1.17); compatible en E1 (vault-local, misma API HTTP)", "Ver amenazas a la validez"),
    ("GraphQL Gateway", "Real", "Strawberry"),
    ("inventory, orders, clients, payments", "Real", "FastAPI propios"),
    ("PostgreSQL", "Real", "PostgreSQL 16 (E1: 16.2 local; E2: postgres:16-alpine)"),
    ("Webpay Plus (Transbank)", "Sandbox del proveedor real (ambiente de integraci\u00f3n)", "Proveedor por defecto en docker compose; se prueba en P18 (manual, requiere internet) y contra un doble del contrato en W01\u2013W04"),
    ("Pasarela de pago SandboxPay", "Doble de prueba declarado", "SandboxPay local: simula el contrato; no demuestra interoperabilidad con un proveedor real"),
    ("Anal\u00edtica", "No aplica", "ADR-02 de la Unidad 2, se mantiene"),
    ("gRPC", "No aplica", "ADR-01 de la Unidad 2, se mantiene"),
]

# Criterios de aceptacion observables (Etapa 2, paso 1).
CRITERIOS = {
    "CA01": "Un cliente con sesi\u00f3n que confirma un carrito y aprueba el pago en el sandbox ve su pedido como \u00abPagado\u00bb en Mis pedidos; "
            "en la base, el pedido queda \u00abpagado\u00bb, existe exactamente un pago \u00abaprobado\u00bb con el mismo monto y el stock baj\u00f3 en la cantidad comprada. "
            "El resultado se mantiene al recargar y en una sesi\u00f3n nueva.",
    "CA02": "Si la cantidad pedida supera el stock, la interfaz muestra \u00abNo hay stock suficiente\u00bb con el producto y lo disponible; "
            "la API responde 409; no se crea ning\u00fan pedido visible y el stock no cambia.",
    "CA03": "Si el pago se rechaza en el sandbox, el pedido queda \u00abPendiente de pago\u00bb con el pago \u00abRechazado\u00bb y la opci\u00f3n \u00abPagar\u00bb; "
            "un segundo intento aprobado deja el pedido \u00abPagado\u00bb con un solo pago aprobado.",
    "CA04": "Si la respuesta de \u00abConfirmar y pagar\u00bb se pierde despu\u00e9s de que el servidor cre\u00f3 el pedido y el cliente vuelve a confirmar, "
            "el sistema registra un solo pedido y una sola reserva de stock para ese carrito.",
    "CA05": "Con inventory detenido, el cat\u00e1logo no presenta productos como disponibles ni comprables: informa que no se pudo cargar. "
            "Al volver inventory, el cat\u00e1logo se recupera sin reiniciar otros servicios.",
    "CA06": "Con inventory detenido, \u00abConfirmar y pagar\u00bb responde un mensaje comprensible (503), el carrito se conserva y no queda "
            "ning\u00fan pedido visible ni stock reservado; al volver inventory, la misma compra se completa.",
    "CA07": "Mis pedidos muestra, para cada pedido del cliente, el mismo estado, total y estado de pago que guardan orders y payments.",
    "CA08": "Cancelar un pedido pendiente lo deja \u00abCancelado\u00bb en la interfaz y en la base, devuelve el stock reservado y anula el pago vivo; "
            "el cambio se mantiene al recargar.",
    "CA09": "Un cliente no puede leer ni cancelar un pedido ajeno: la API responde 404 sin datos del pedido y la base no cambia. "
            "Cancelar un pedido pagado responde 409 sin cambios.",
    "CA10": "Con payments detenido, Mis pedidos muestra los pedidos y un aviso de que hay datos que no se pudieron cargar; "
            "no presenta el pago como inexistente sin advertirlo. Al volver payments, la vista se completa.",
    "CA11": "Una consulta GraphQL que excede el l\u00edmite de alias o pide una operaci\u00f3n de administrador desde una sesi\u00f3n de cliente "
            "se rechaza con un error y sin datos.",
    "CA12": "Guardar \u00abMis datos\u00bb con valores v\u00e1lidos muestra \u00abDatos guardados.\u00bb; los valores se mantienen al recargar, en una sesi\u00f3n nueva y en la base.",
    "CA13": "Guardar \u00abMis datos\u00bb con un correo que pertenece a otro cliente muestra un mensaje de error comprensible y la base no cambia.",
    "CA14": "Sin sesi\u00f3n o con la sesi\u00f3n expirada, la cuenta pide iniciar sesi\u00f3n, la API protegida responde 401 y ning\u00fan dato cambia.",
    "CA15": "Un cliente sin rol admin no ve la administraci\u00f3n y sus llamadas a rutas de administraci\u00f3n responden 403 sin cambios en la base.",
    "CA17": "En escritorio (1366\u00d7768) y en m\u00f3vil emulado (Pixel 7), las pantallas de los recorridos cr\u00edticos no tienen desplazamiento "
            "horizontal de la p\u00e1gina y su acci\u00f3n principal es visible y usable.",
    "CA18": "Con Webpay Plus en ambiente de integraci\u00f3n, una compra con tarjeta de prueba aprobada deja el pedido \u00abPagado\u00bb solo despu\u00e9s de que "
            "payments confirma la transacci\u00f3n con Transbank (PUT) y el monto y la orden coinciden; si el cliente rechaza o anula, el pedido "
            "queda \u00abPendiente de pago\u00bb con la opci\u00f3n \u00abPagar\u00bb.",
    "CA16": "Con clients detenido, Mis datos informa un error comprensible sin borrar lo escrito; al volver clients, guardar funciona.",
}

ESCRITORIO = "escritorio"
MOVIL = "movil"

# Fichas de prueba (Etapa 2, pasos 2 y 3).
PRUEBAS = [
    dict(id="P01", recorrido="RC1", flujo="F01, F04, F05", requisito="R01, R03, R04", criterio="CA01", tipo="\u00c9xito",
         riesgo="Una compra aprobada que no queda registrada o que descuenta mal el stock.",
         precondiciones="Datos semilla; usuario de prueba nuevo con perfil; servicios arriba; Vault con secretos cargados.",
         procedimiento=["Iniciar sesi\u00f3n como el usuario de prueba.", "Agregar 1 unidad de choco-6 desde el cat\u00e1logo.",
                        "En el carrito, completar contacto, elegir retiro y tarjeta, aceptar t\u00e9rminos y \u00abConfirmar y pagar\u00bb.",
                        "En SandboxPay, \u00abAprobar pago\u00bb.", "Al volver a Mi cuenta, leer la fila del pedido.",
                        "Recargar y abrir una sesi\u00f3n nueva en otro contexto del navegador."],
         esperado="Interfaz: \u00abPago aprobado\u00bb y fila \u00abPagado\u00bb. Contrato: POST /api/orders 201 y POST /api/payments 201 con redirect_url. "
                  "Datos: pedido pagado, un pago aprobado con el monto del pedido, stock \u22121, reserva confirmada.",
         verificacion="Capturas, red saneada con X-Request-ID, logs por rid, consulta en PostgreSQL antes y despu\u00e9s.",
         restauracion="Usa un usuario y un pedido nuevos; el entorno completo se restaura al iniciar cada ejecuci\u00f3n."),
    dict(id="P02", recorrido="RC1", flujo="F04", requisito="R03", criterio="CA02", tipo="Rechazo",
         riesgo="Vender sin stock o dejar reservas a medias cuando dos clientes compran lo mismo.",
         precondiciones="Usuario de prueba con sesi\u00f3n; stock de choco-4 le\u00eddo antes de empezar; un segundo cliente de prueba.",
         procedimiento=["Agregar al carrito todo el stock disponible de choco-4 desde el detalle del producto.",
                        "Otro cliente compra 1 unidad de choco-4 (preparaci\u00f3n del fallo, por la API).",
                        "\u00abConfirmar y pagar\u00bb con transferencia."],
         esperado="Interfaz: \u00abNo hay stock suficiente\u2026\u00bb y carrito conservado. Contrato: POST /api/orders 409. "
                  "Datos: sin pedido nuevo visible; stock igual al que dej\u00f3 el otro cliente.",
         verificacion="Captura, red, logs por rid, conteo de pedidos y stock en PostgreSQL.",
         restauracion="Se cancela el pedido del otro cliente al final."),
    dict(id="P03", recorrido="RC1", flujo="F05, F16", requisito="R04", criterio="CA03", tipo="L\u00edmite / recuperaci\u00f3n",
         riesgo="Un pago rechazado bloquea el pedido o permite dos pagos aprobados.",
         precondiciones="Usuario de prueba con sesi\u00f3n.",
         procedimiento=["Comprar 1 unidad de choco-6 con tarjeta.", "En SandboxPay, \u00abRechazar pago\u00bb.",
                        "En Mi cuenta, pulsar \u00abPagar\u00bb en ese pedido.", "En SandboxPay, \u00abAprobar pago\u00bb."],
         esperado="Tras el rechazo: \u00abPendiente de pago\u00bb, pago \u00abRechazado\u00bb y bot\u00f3n \u00abPagar\u00bb. Tras el reintento: \u00abPagado\u00bb. "
                  "Datos: dos pagos del pedido, uno rechazado y uno aprobado.",
         verificacion="Capturas de ambos estados, red, logs, consulta de pagos en PostgreSQL.",
         restauracion="Pedido nuevo del usuario de prueba."),
    dict(id="P04", recorrido="RC1", flujo="F04", requisito="R03", criterio="CA04", tipo="L\u00edmite / recuperaci\u00f3n",
         riesgo="Un corte de red en el peor momento duplica el pedido y la reserva de stock.",
         precondiciones="Usuario de prueba con sesi\u00f3n. Preparaci\u00f3n del fallo: el navegador descarta la respuesta del primer POST /api/orders "
                        "despu\u00e9s de que llega al servidor (route de Playwright).",
         procedimiento=["Agregar 1 unidad de choco-6.", "\u00abConfirmar y pagar\u00bb con transferencia: la respuesta se pierde.",
                        "Leer el mensaje y volver a pulsar \u00abConfirmar y pagar\u00bb."],
         esperado="Interfaz: tras el reintento, el pedido queda registrado. Datos: un solo pedido visible y una sola reserva para ese carrito.",
         verificacion="Capturas, red de ambos intentos, logs, conteo de pedidos y reservas en PostgreSQL.",
         restauracion="Pedidos nuevos del usuario de prueba."),
    dict(id="P05", recorrido="RC1", flujo="F01", requisito="R01", criterio="CA05", tipo="Fallo y recuperaci\u00f3n",
         riesgo="Mostrar precios o stock que no son los reales y dejar comprar productos que no existen.",
         precondiciones="Preparaci\u00f3n del fallo: inventory detenido (proceso o contenedor).",
         procedimiento=["Abrir el cat\u00e1logo con inventory detenido.", "Observar el mensaje y los botones \u00abAgregar\u00bb.",
                        "Levantar inventory y recargar el cat\u00e1logo."],
         esperado="Interfaz: mensaje de cat\u00e1logo no disponible y ning\u00fan producto comprable mientras inventory est\u00e1 detenido; "
                  "tras levantarlo, productos de la API. Contrato: GET /api/products 503 y luego 200.",
         verificacion="Capturas antes y despu\u00e9s, red, logs del Gateway.",
         restauracion="Se levanta inventory al final, aunque la prueba falle."),
    dict(id="P06", recorrido="RC1", flujo="F04", requisito="R03", criterio="CA06", tipo="Fallo y recuperaci\u00f3n",
         riesgo="Pedidos hu\u00e9rfanos o stock apartado cuando inventory no responde.",
         precondiciones="Usuario de prueba con 1 unidad de choco-6 en el carrito. Preparaci\u00f3n del fallo: inventory detenido despu\u00e9s de cargar el carrito.",
         procedimiento=["Con inventory detenido, \u00abConfirmar y pagar\u00bb con transferencia.", "Leer el mensaje y el carrito.",
                        "Levantar inventory y volver a confirmar."],
         esperado="Interfaz: mensaje comprensible y carrito intacto; luego \u00abpendiente de pago\u00bb. Contrato: 503 y luego 201. "
                  "Datos: sin pedido visible ni reserva durante el fallo; un pedido tras recuperarse.",
         verificacion="Capturas, red, logs, consulta de pedidos visibles y reservas.",
         restauracion="Se levanta inventory al final, aunque la prueba falle."),
    dict(id="P07", recorrido="RC2", flujo="F07", requisito="R07", criterio="CA07", tipo="\u00c9xito",
         riesgo="La pantalla y el backend muestran estados distintos.",
         precondiciones="Cuenta semilla \u00abana\u00bb con los pedidos 1001 (pagado) y 1003 (pendiente).",
         procedimiento=["Iniciar sesi\u00f3n como ana.", "Leer Mis pedidos.", "Comparar cada fila con orders y payments en la base."],
         esperado="Interfaz: cada fila con el estado, total y pago de la base. Contrato: POST /api/graphql 200 sin errores.",
         verificacion="Captura, respuesta GraphQL, logs por rid (GraphQL \u2192 orders, payments, inventory), consulta en PostgreSQL.",
         restauracion="Solo lectura."),
    dict(id="P08", recorrido="RC2", flujo="F08", requisito="R07", criterio="CA08", tipo="\u00c9xito (cambio de estado)",
         riesgo="Cancelar sin devolver stock o sin anular el pago.",
         precondiciones="Usuario de prueba con un pedido nuevo pendiente de transferencia.",
         procedimiento=["En Mis pedidos, \u00abCancelar\u00bb ese pedido.", "Recargar la p\u00e1gina."],
         esperado="Interfaz: \u00abCancelado\u00bb y pago \u00abAnulado\u00bb. Contrato: POST /api/orders/{id}/cancel 200. "
                  "Datos: pedido cancelado, reserva liberada, stock devuelto, pago anulado, evento registrado.",
         verificacion="Capturas, red, logs, consulta antes y despu\u00e9s.",
         restauracion="Pedido nuevo del usuario de prueba."),
    dict(id="P09", recorrido="RC2", flujo="F07, F08", requisito="R07", criterio="CA09", tipo="Rechazo",
         riesgo="Un cliente ve o cancela pedidos de otro.",
         precondiciones="Sesi\u00f3n de ana; pedido 1002 pertenece a ernesto; 1001 est\u00e1 pagado.",
         procedimiento=["Con la sesi\u00f3n del navegador, pedir GET /api/orders/1002 y POST /api/orders/1002/cancel.",
                        "Pedir pedido(id: 1002) por GraphQL.", "Pedir POST /api/orders/1001/cancel."],
         esperado="Contrato: 404 sin datos para 1002 y pedido null en GraphQL; 409 para 1001. Datos: 1001 y 1002 sin cambios.",
         verificacion="Red, logs por rid, consulta de 1001 y 1002 antes y despu\u00e9s.",
         restauracion="No cambia datos."),
    dict(id="P10", recorrido="RC2", flujo="F07", requisito="R07", criterio="CA10", tipo="Fallo y recuperaci\u00f3n",
         riesgo="Presentar un pedido pagado como si no tuviera pago.",
         precondiciones="Sesi\u00f3n de ana. Preparaci\u00f3n del fallo: payments detenido.",
         procedimiento=["Abrir Mis pedidos con payments detenido.", "Levantar payments y recargar."],
         esperado="Interfaz: pedidos visibles y aviso de datos incompletos; luego, pagos visibles sin aviso. Contrato: GraphQL 200 con errors y luego sin errors.",
         verificacion="Capturas, red, logs.",
         restauracion="Se levanta payments al final, aunque la prueba falle."),
    dict(id="P11", recorrido="RC2", flujo="F07", requisito="R07", criterio="CA11", tipo="L\u00edmite",
         riesgo="Consultas abusivas o escalamiento de privilegios por GraphQL.",
         precondiciones="Sesi\u00f3n de ana.",
         procedimiento=["Enviar desde el navegador una consulta con 12 alias de misPedidos.", "Enviar la consulta pedidosAdmin."],
         esperado="Contrato: ambas con errors y sin data \u00fatil.",
         verificacion="Red, logs del GraphQL Gateway por rid.",
         restauracion="Solo lectura."),
    dict(id="P12", recorrido="RC3", flujo="F09", requisito="R06", criterio="CA12", tipo="\u00c9xito (cambio de estado)",
         riesgo="Datos de despacho que no se guardan o se guardan mal.",
         precondiciones="Usuario de prueba con sesi\u00f3n.",
         procedimiento=["En Mis datos, cambiar tel\u00e9fono, direcci\u00f3n y comuna y guardar.", "Recargar.", "Abrir una sesi\u00f3n nueva."],
         esperado="Interfaz: \u00abDatos guardados.\u00bb y valores nuevos tras recargar y en la sesi\u00f3n nueva. Contrato: PUT /api/clients/me 200. Datos: fila de clients actualizada.",
         verificacion="Capturas, red, logs, consulta en PostgreSQL.",
         restauracion="Usuario de prueba."),
    dict(id="P13", recorrido="RC3", flujo="F09", requisito="R06", criterio="CA13", tipo="Rechazo",
         riesgo="Un cliente toma el correo de otro.",
         precondiciones="Usuario de prueba con sesi\u00f3n; el correo ernesto@example.com pertenece a otro cliente.",
         procedimiento=["En Mis datos, escribir el correo de ernesto y guardar."],
         esperado="Interfaz: mensaje de correo en uso. Contrato: 409. Datos: fila del usuario de prueba sin cambios.",
         verificacion="Captura, red, logs, consulta antes y despu\u00e9s.",
         restauracion="No cambia datos."),
    dict(id="P14", recorrido="RC3", flujo="F03, F09", requisito="R05, R06", criterio="CA14", tipo="Rechazo (sesi\u00f3n)",
         riesgo="Operar con una sesi\u00f3n vencida o sin sesi\u00f3n.",
         precondiciones="Usuario de prueba con sesi\u00f3n abierta en Mis datos. Preparaci\u00f3n del fallo: la sesi\u00f3n se vence en la base (expira = 0).",
         procedimiento=["Con la sesi\u00f3n vencida, cambiar el tel\u00e9fono y guardar.", "Abrir cuenta.php en un contexto sin sesi\u00f3n.",
                        "Pedir GET /api/clients/me sin sesi\u00f3n."],
         esperado="Interfaz: pide iniciar sesi\u00f3n. Contrato: 401. Datos: tel\u00e9fono sin cambios.",
         verificacion="Capturas, red, logs, consulta antes y despu\u00e9s.",
         restauracion="La sesi\u00f3n vencida queda inutilizable; el usuario de prueba vuelve a iniciar sesi\u00f3n si se necesita."),
    dict(id="P15", recorrido="RC3", flujo="F13", requisito="R11", criterio="CA15", tipo="Rechazo (rol)",
         riesgo="Un cliente usa funciones de administraci\u00f3n.",
         precondiciones="Sesi\u00f3n de ana (rol user); pedido 1003 pendiente.",
         procedimiento=["Abrir Mi cuenta y revisar que no aparezca la administraci\u00f3n.",
                        "Pedir GET /api/admin/orders y PATCH /api/admin/orders/1003/estado."],
         esperado="Interfaz: sin secciones de admin. Contrato: 403. Datos: 1003 sin cambios.",
         verificacion="Captura, red, logs, consulta de 1003.",
         restauracion="No cambia datos."),
    dict(id="P16", recorrido="RC3", flujo="F09", requisito="R06", criterio="CA16", tipo="Fallo y recuperaci\u00f3n",
         riesgo="Perder lo escrito o mostrar un error t\u00e9cnico cuando clients no responde.",
         precondiciones="Usuario de prueba en Mis datos. Preparaci\u00f3n del fallo: clients detenido.",
         procedimiento=["Con clients detenido, cambiar el tel\u00e9fono y guardar.", "Levantar clients y guardar de nuevo."],
         esperado="Interfaz: mensaje comprensible y el valor escrito se conserva; luego \u00abDatos guardados.\u00bb. Contrato: 503 y luego 200.",
         verificacion="Capturas, red, logs, consulta en PostgreSQL.",
         restauracion="Se levanta clients al final, aunque la prueba falle."),
]

PRUEBAS.append(dict(
    id="P17", recorrido="Transversal", flujo="F01, F02, F04, F07, F09", requisito="R01\u2013R03, R06, R07", criterio="CA17",
    tipo="L\u00edmite (interfaz responsiva)",
    riesgo="En el tel\u00e9fono, una tabla o un formulario m\u00e1s ancho que la pantalla esconde estados o botones.",
    precondiciones="Sesi\u00f3n de ana con 1 producto en el carrito.",
    procedimiento=["Abrir inicio, cat\u00e1logo, detalle, carrito y Mi cuenta.",
                   "En cada pantalla medir el ancho del documento contra el del viewport.",
                   "Comprobar que la acci\u00f3n principal (Agregar, Confirmar, filas de pedidos) es visible y usable."],
    esperado="Ancho del documento \u2264 ancho del viewport y acci\u00f3n principal visible en cada pantalla, en ambos viewports.",
    verificacion="Capturas de cada pantalla y medici\u00f3n registrada en el resultado.",
    restauracion="Deja 1 producto en el carrito del navegador de prueba (se descarta al cerrar el contexto)."))

PRUEBAS.append(dict(
    id="P18", recorrido="RC1", flujo="F05", requisito="R04", criterio="CA18", tipo="\u00c9xito y rechazo (manual)",
    riesgo="Marcar pagado un pedido sin confirmaci\u00f3n del proveedor real, o perder un pago aprobado.",
    precondiciones="E2 (docker compose) con PASARELA_PROVEEDOR=webpay y salida a internet hacia webpay3gint.transbank.cl; "
                   "credenciales p\u00fablicas de integraci\u00f3n en Vault.",
    procedimiento=["Comprar 1 producto con tarjeta.", "En Webpay: tarjeta 4051 8856 0044 6623, CVV 123, fecha futura; "
                   "RUT 11.111.111-1, clave 123; aceptar.", "Comprobar \u00abPagado\u00bb en Mis pedidos.",
                   "Repetir y rechazar en la p\u00e1gina del banco de prueba; luego \u00abPagar\u00bb y aprobar."],
    esperado="Aprobado: \u00abPagado\u00bb, pago aprobado en payments, log \u00abwebpay: pago=\u2026 aprobado (status=AUTHORIZED response_code=0)\u00bb. "
             "Rechazado: \u00abPendiente de pago\u00bb, pago rechazado y bot\u00f3n \u00abPagar\u00bb.",
    verificacion="Capturas del formulario de Transbank y de Mis pedidos, logs de payments y gateway por X-Request-ID, consulta de payments.pagos.",
    restauracion="docker compose down -v; docker compose up -d.",
    manual=True))

PRUEBAS += [
    dict(id="P19", recorrido="\u2014", flujo="F10, F11, F15", requisito="R08, R09, R12", criterio="CA20", tipo="\u00c9xito (cambio de estado)",
         riesgo="Una cotizaci\u00f3n o un reclamo que no llega al equipo.", precondiciones="Sin sesi\u00f3n; cuenta admin ernesto.",
         procedimiento=["Enviar una cotizaci\u00f3n desde Inicio y un mensaje desde Sobre Nosotros.",
                        "Entrar como ernesto y ver ambas en Solicitudes de clientes.", "Marcar la cotizaci\u00f3n como respondida."],
         esperado="Interfaz: N\u00b0 de solicitud al cliente; filas \u00abNueva\u00bb y luego \u00abRespondida\u00bb para el admin. Datos: 2 filas en clients.solicitudes.",
         verificacion="Capturas, red, logs, consulta en PostgreSQL.", restauracion="Solicitudes nuevas; el entorno se restaura por ejecuci\u00f3n."),
    dict(id="P20", recorrido="\u2014", flujo="F13, F14", requisito="R11", criterio="CA22", tipo="\u00c9xito y rechazo",
         riesgo="Despachar un pedido sin pago o saltarse estados.", precondiciones="Pedido nuevo del usuario de prueba, pendiente de transferencia.",
         procedimiento=["Entrar como ernesto; \u00abConfirmar transferencia\u00bb y \u00abPreparar\u00bb.", "Intentar pasar el pedido a \u00abentregado\u00bb directamente."],
         esperado="Interfaz: \u00abTransferencia confirmada\u00bb y \u00abEn preparaci\u00f3n\u00bb. Contrato: 409 en el salto. Datos: pago aprobado y eventos en orden.",
         verificacion="Capturas, red, logs, consulta en PostgreSQL.", restauracion="Pedido nuevo del usuario de prueba."),
    dict(id="P21", recorrido="\u2014", flujo="F12", requisito="R10", criterio="CA21", tipo="\u00c9xito y rechazo",
         riesgo="Un producto mal cargado o modificable por un visitante.", precondiciones="Cuenta admin ernesto; imagen PNG del sitio.",
         procedimiento=["Crear un producto con imagen.", "Verlo como visitante.", "Editar el precio y darlo de baja.",
                        "Intentar crear un producto sin sesi\u00f3n."],
         esperado="Interfaz: mensajes de agregado, actualizado y eliminado. Contrato: 401/403 sin rol. Datos: producto con 1 imagen, precio editado, activo = 0.",
         verificacion="Capturas, red, logs, consulta en PostgreSQL.", restauracion="El producto queda dado de baja."),
    dict(id="P22", recorrido="\u2014", flujo="F02", requisito="R02", criterio="CA19", tipo="\u00c9xito",
         riesgo="Mostrar un precio distinto del que cobra el servidor.", precondiciones="Sin sesi\u00f3n.",
         procedimiento=["Abrir el detalle de choco-3.", "Agregarlo al carrito."],
         esperado="El precio y el stock en pantalla y en el carrito son los de inventory.",
         verificacion="Captura, red, consulta en PostgreSQL.", restauracion="Solo lectura."),
]

# Objetivos de rendimiento (Etapa 2, paso 5): se fijan antes de medir.
RENDIMIENTO = [
    dict(escenario="Cat\u00e1logo an\u00f3nimo", objetivo_p95_ms=500, errores_max="0 %"),
    dict(escenario="Mis pedidos (GraphQL, 3 subsistemas)", objetivo_p95_ms=800, errores_max="0 %"),
    dict(escenario="Crear y cancelar pedido", objetivo_p95_ms=1000, errores_max="0 %"),
]
RENDIMIENTO_CONDICIONES = ("20 usuarios concurrentes, 20 s por escenario, todo en una m\u00e1quina; mismos objetivos de la Unidad 2 "
                           "(ADR de anal\u00edtica), elegidos para un pico estimado de 20 clientes en fechas especiales.")


# Requisitos del caso (Unidad 2) con sus criterios y pruebas: base de la matriz de trazabilidad.
REQUISITOS = [
    dict(id="R01", texto="Ver el cat\u00e1logo y filtrarlo sin iniciar sesi\u00f3n", flujos="F01", pantalla="P01 Cat\u00e1logo", rol="Visitante",
         servicios="S01, S03 \u2192 inventory", criterios="CA05, CA17", pruebas="P05, P17", regresion="test_V01_catalogo_anonimo"),
    dict(id="R02", texto="Ver el detalle de un producto", flujos="F02", pantalla="P02 Producto", rol="Visitante",
         servicios="S02 \u2192 inventory", criterios="CA17, CA19", pruebas="P17, P22", regresion="test_N08_mis_pedidos_refleja_el_backend"),
    dict(id="R03", texto="Armar un carrito y confirmar un pedido", flujos="F04", pantalla="P03 Carrito", rol="Cliente",
         servicios="S14, S07 \u2192 clients, orders, inventory", criterios="CA01, CA02, CA04, CA06, CA17", pruebas="P01, P02, P04, P06, P17",
         regresion="test_F04_sin_stock, test_N08_mis_pedidos_refleja_el_backend"),
    dict(id="R04", texto="Pagar con tarjeta (Webpay o sandbox) o transferencia", flujos="F05, F06, F16", pantalla="P03, SandboxPay/Webpay, P04",
         rol="Cliente; proveedor", servicios="S16, S17, S23, S24 \u2192 payments, orders; pasarela", criterios="CA01, CA03, CA18",
         pruebas="P01, P03, P18", regresion="test_F01_compra_con_pasarela_y_aviso_duplicado, test_F02_pago_rechazado_permite_reintentar, "
                                         "test_V07_pago_no_se_confirma_con_datos_del_frontend, test_W01, test_W02, test_W03, test_W04"),
    dict(id="R05", texto="Crear una cuenta, iniciar y cerrar sesi\u00f3n", flujos="F03", pantalla="P04 Cuenta", rol="Visitante / Cliente",
         servicios="A01\u2013A04 \u2192 Auth Service", criterios="CA14", pruebas="P14",
         regresion="test_N06_cerrar_sesion_revoca_la_cookie, test_N07_login_incorrecto_no_abre_sesion, test_V11_logout_revoca_en_el_servidor"),
    dict(id="R06", texto="Ver y editar los datos personales", flujos="F09", pantalla="P04 Mis datos", rol="Cliente",
         servicios="S13, S14 \u2192 clients", criterios="CA12, CA13, CA14, CA16, CA17", pruebas="P12, P13, P14, P16, P17",
         regresion="test_N05_perfil_se_lee_y_guarda_en_el_backend"),
    dict(id="R07", texto="Ver los pedidos propios y cancelar los pendientes", flujos="F07, F08", pantalla="P04 Mis pedidos", rol="Cliente",
         servicios="S19 \u2192 GraphQL \u2192 orders, payments, inventory, clients; S10 \u2192 orders", criterios="CA07, CA08, CA09, CA10, CA11, CA17",
         pruebas="P07, P08, P09, P10, P11, P17", regresion="test_F03_cancelar_devuelve_stock, test_V04_pedido_ajeno"),
    dict(id="R08", texto="Solicitar una cotizaci\u00f3n", flujos="F10", pantalla="P05 Pedidos Especiales", rol="Visitante / Cliente",
         servicios="S20 \u2192 clients", criterios="CA20", pruebas="P19", regresion="test_F09_cotizacion_y_contacto_llegan_al_admin"),
    dict(id="R09", texto="Enviar un mensaje de contacto", flujos="F11", pantalla="P06 Sobre Nosotros", rol="Visitante / Cliente",
         servicios="S20 \u2192 clients", criterios="CA20", pruebas="P19", regresion="test_F09_cotizacion_y_contacto_llegan_al_admin"),
    dict(id="R10", texto="Administrar productos con im\u00e1genes", flujos="F12", pantalla="P04 (admin)", rol="Administrador",
         servicios="S04\u2013S06 \u2192 inventory", criterios="CA21", pruebas="P21",
         regresion="test_F08_admin_crud_producto, test_N04_admin_gestiona_pedidos_y_productos"),
    dict(id="R11", texto="Gestionar pedidos y confirmar transferencias", flujos="F13, F14", pantalla="P04 (admin)", rol="Administrador",
         servicios="S11, S12, S18, S19 \u2192 orders, payments, GraphQL", criterios="CA15, CA22", pruebas="P15, P20",
         regresion="test_F05_transferencia_confirmada_por_admin_y_despacho, test_N04_admin_gestiona_pedidos_y_productos, "
                   "test_V03_admin_desde_rol_sin_permiso"),
    dict(id="R12", texto="Revisar solicitudes de clientes", flujos="F15", pantalla="P04 (admin)", rol="Administrador",
         servicios="S21, S22 \u2192 clients", criterios="CA20", pruebas="P19", regresion="test_F09_cotizacion_y_contacto_llegan_al_admin"),
]

# Criterios de los flujos no criticos: se comprueban con la regresion automatizada.
CRITERIOS.update({
    "CA19": "El detalle de un producto muestra el precio y el stock que entrega inventory y permite agregarlo al carrito.",
    "CA20": "Una cotizaci\u00f3n o un mensaje enviado (con o sin sesi\u00f3n) queda registrado en clients y aparece al administrador, que puede marcarlo respondido.",
    "CA21": "El administrador crea, edita y da de baja productos con im\u00e1genes validadas; un cliente no puede hacerlo.",
    "CA22": "El administrador confirma una transferencia y avanza el pedido por estados v\u00e1lidos; una transici\u00f3n inv\u00e1lida se rechaza con 409.",
})

# Regla para consolidar repeticiones (se fija antes de resumir, Etapa 6 paso 2).
REGLA_CONSOLIDACION = ("Una prueba distinta (Pxx) se cuenta como aprobada en una versi\u00f3n solo si qued\u00f3 aprobada en todas sus ejecuciones "
                       "y en ambos viewports de esa versi\u00f3n. Si en alguna qued\u00f3 fallida, cuenta como fallida (si altern\u00f3, se informa adem\u00e1s "
                       "como intermitente). Si alguna qued\u00f3 bloqueada y ninguna fallida, cuenta como bloqueada. Las ejecuciones de versiones distintas no se suman.")


def prueba(pid: str) -> dict:
    return next(p for p in PRUEBAS if p["id"] == pid)
