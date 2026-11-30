"""Registro del proceso: versiones, incrementos (bitacora) e incidencias. Lo usa consolidar.py."""

VERSIONES = [
    dict(version="v3.0", descripcion="L\u00ednea base: entrega de la Semana 16 tal como est\u00e1 en el repositorio.",
         commit="52b1460 (origin/main, carpeta \u00abSemana 16\u00bb)", fecha="2026-11-23", carpeta="Semana 16"),
    dict(version="v3.1", descripcion="Versi\u00f3n final: correcciones de las incidencias INC01 a INC05.",
         commit="Pendiente: se identifica por la huella del c\u00f3digo hasta que se suba al repositorio",
         fecha="2026-11-29", carpeta="Semana 17 Evaluacion 3"),
]

# Incrementos de integracion (Etapa 3). Los dos primeros son historia previa, ya integrada en la linea base.
BITACORA = [
    dict(id="I00", fecha="2026-11-23", version="v3.0 (52b1460)", flujo="Todos",
         diferencia="Semana 15\u201316: los siete servicios leen sus secretos desde Vault; persistencia en PostgreSQL con un esquema y un rol por servicio.",
         cambio="Integraci\u00f3n previa a esta evaluaci\u00f3n (ver docs/SEMANA15.md y docs/SEMANA16.md).",
         prueba="Regresi\u00f3n automatizada (126 pruebas)", estado="Integrado", siguiente="L\u00ednea base de la Evaluaci\u00f3n 3"),
    dict(id="I01", fecha="2026-11-29", version="v3.0", flujo="Todos",
         diferencia="Contrato frontend \u2192 Gateway: 21 llamadas de js/api.js comparadas con la tabla de rutas.",
         cambio="Ninguno: todas tienen ruta publicada (validacion/contratos.py).",
         prueba="Comparaci\u00f3n de contratos; RUN01 y RUN02", estado="Sin diferencias", siguiente="Ejecutar el protocolo"),
    dict(id="I02", fecha="2026-11-29", version="v3.0 \u2192 v3.1", flujo="F01",
         diferencia="El cat\u00e1logo usaba un respaldo local (data/productos.php) cuando inventory no respond\u00eda.",
         cambio="Se elimina el respaldo; el cat\u00e1logo y el detalle muestran un mensaje y un bot\u00f3n para reintentar.",
         prueba="P05", estado="Corregido", siguiente="Revalidar en RUN03 y RUN04", incidencia="INC01"),
    dict(id="I03", fecha="2026-11-29", version="v3.0 \u2192 v3.1", flujo="F04",
         diferencia="POST /api/orders no ten\u00eda protecci\u00f3n ante reintentos.",
         cambio="Cabecera Idempotency-Key: el carrito la genera, el Gateway la reenv\u00eda y orders devuelve el mismo pedido.",
         prueba="P04; unitarias test_reintento_con_la_misma_clave_no_duplica y relacionadas", estado="Corregido",
         siguiente="Revalidar", incidencia="INC02"),
    dict(id="I04", fecha="2026-11-29", version="v3.0 \u2192 v3.1", flujo="F08",
         diferencia="orders no avisaba a payments al cancelar; el pago quedaba \u00abpendiente\u00bb en payments.",
         cambio="Nueva ruta interna POST /internal/payments/anular y nueva credencial orders \u2192 payments en Vault (13 en total).",
         prueba="P08; unitarias test_cancelar_avisa_a_payments, test_cancelacion_anula_los_pagos_pendientes", estado="Corregido",
         siguiente="Revalidar", incidencia="INC03"),
    dict(id="I05", fecha="2026-11-29", version="v3.0 \u2192 v3.1", flujo="F09",
         diferencia="Mis datos mostraba \u00abSesi\u00f3n requerida\u00bb con la sesi\u00f3n vencida, sin pedir iniciar sesi\u00f3n.",
         cambio="cuenta.js trata el 401 al guardar como sesi\u00f3n expirada.", prueba="P14", estado="Corregido",
         siguiente="Revalidar", incidencia="INC04"),
    dict(id="I06", fecha="2026-11-29", version="v3.0 \u2192 v3.1", flujo="F07, F09",
         diferencia="En m\u00f3vil, Mi cuenta era m\u00e1s ancha que la pantalla.",
         cambio="El contenedor de la tabla contiene el texto oculto (position: relative).", prueba="P17", estado="Corregido", siguiente="Revalidar", incidencia="INC05"),
]

BITACORA.append(dict(
    id="I07", fecha="2026-11-29", version="v3.1", flujo="F05, F16",
    diferencia="El pago con tarjeta usaba solo el simulador propio (SandboxPay), que no demuestra interoperabilidad con un proveedor real.",
    cambio="Adaptador de Webpay Plus (API REST v1.2, ambiente de integraci\u00f3n de Transbank): creaci\u00f3n de la transacci\u00f3n, "
           "formulario por POST con token_ws, retorno S23/S24 en el Gateway y confirmaci\u00f3n (PUT) en payments, que verifica estado, "
           "monto y orden de compra. Credenciales en Vault. SandboxPay queda para las pruebas autom\u00e1ticas.",
    prueba="Unitarias de Webpay (8), W01\u2013W04 contra un doble del contrato y P18 manual en E2", estado="Integrado",
    siguiente="Ejecutar P18 con internet en E2"))

INCIDENCIAS = [
    dict(id="INC01", prueba="P05", criterio="CA05", prioridad="Alta",
         sintoma="Con inventory detenido, el cat\u00e1logo muestra 6 productos con precios y botones \u00abAgregar\u00bb activos.",
         impacto="El cliente ve precios y stock que no vienen del servicio y puede llenar un carrito con productos que quiz\u00e1s ya no existen. "
                 "Un fallo de una dependencia se presenta como informaci\u00f3n completa y v\u00e1lida.",
         reproducir="Detener inventory y abrir catalogo.php.",
         esperado="Mensaje de cat\u00e1logo no disponible y ning\u00fan producto comprable.",
         causa="Confirmada: js/api.js usaba window.CHOCO_DEMO_PRODUCTS (inyectado por catalogo.php desde data/productos.php) cuando GET /api/products fallaba.",
         correccion="Se elimina el respaldo local en api.js, catalogo.php y producto.php; catalogo.js y producto.js muestran el error con \u00abReintentar\u00bb.",
         archivos="chocomania-frontend/js/api.js, js/catalogo.js, js/producto.js, js/cuenta.js, catalogo.php, producto.php; se borra data/productos.php"),
    dict(id="INC02", prueba="P04", criterio="CA04", prioridad="Alta",
         sintoma="Si la respuesta de \u00abConfirmar y pagar\u00bb se pierde y el cliente reintenta, quedan 2 pedidos y 2 reservas de stock.",
         impacto="Stock apartado dos veces y un pedido duplicado que el cliente podr\u00eda pagar dos veces.",
         reproducir="Descartar en el navegador la respuesta del primer POST /api/orders (ya procesado por el servidor) y volver a confirmar.",
         esperado="Un solo pedido y una sola reserva.",
         causa="Confirmada: POST /api/orders no ten\u00eda clave de idempotencia; cada solicitud crea un pedido.",
         correccion="El carrito env\u00eda Idempotency-Key (una por carrito); el Gateway la reenv\u00eda solo en S07; orders guarda la clave con "
                    "\u00edndice \u00fanico por usuario y devuelve el pedido existente; el mensaje del carrito explica que reintentar no duplica.",
         archivos="servicios/orders/app.py, schema.sql; servicios/api-gateway/app.py; chocomania-frontend/js/api.js, js/carrito.js"),
    dict(id="INC03", prueba="P08", criterio="CA08", prioridad="Media",
         sintoma="Tras cancelar un pedido pendiente de transferencia, payments conserva el pago en estado \u00abpendiente\u00bb.",
         impacto="La pantalla muestra \u00abAnulado\u00bb porque GraphQL lo deduce, pero payments y orders quedan inconsistentes hasta que alguien intente "
                 "confirmar el pago; un reporte que lea payments contar\u00eda ese pago como pendiente.",
         reproducir="Crear un pedido con transferencia, iniciar el pago y cancelarlo en Mis pedidos; consultar payments.pagos.",
         esperado="Pago \u00abanulado\u00bb en payments.",
         causa="Confirmada: la anulaci\u00f3n era diferida (payments solo anulaba al recibir un aviso o una confirmaci\u00f3n); orders no ten\u00eda "
               "credencial para avisar a payments.",
         correccion="orders llama a POST /internal/payments/anular al cancelar, con una credencial nueva orders \u2192 payments en Vault; si payments "
                    "no responde, se mantiene la anulaci\u00f3n diferida.",
         archivos="servicios/orders/app.py, servicios/payments/app.py, iniciar.py (LLAMADAS), docker-compose.yml"),
    dict(id="INC04", prueba="P14", criterio="CA14", prioridad="Media",
         sintoma="Con la sesi\u00f3n vencida, guardar Mis datos muestra \u00abSesi\u00f3n requerida\u00bb y deja el formulario como si la sesi\u00f3n siguiera abierta.",
         impacto="El cliente no entiende por qu\u00e9 no se guarda y no se le ofrece iniciar sesi\u00f3n; no hay modificaci\u00f3n indebida (la API responde 401).",
         reproducir="Vencer la sesi\u00f3n en la base y guardar Mis datos.",
         esperado="La cuenta pide iniciar sesi\u00f3n.",
         causa="Confirmada: guardarPerfil en cuenta.js no trataba el 401, a diferencia de pedidos y pagos.",
         correccion="guardarPerfil llama a sesionExpirada() ante 401.",
         archivos="chocomania-frontend/js/cuenta.js"),
    dict(id="INC05", prueba="P17", criterio="CA17", prioridad="Media", relacionadas="P21 (m\u00f3vil, RUN03)",
         sintoma="En m\u00f3vil (412 px), Mi cuenta mide 654 px de ancho: la p\u00e1gina se desplaza en horizontal (P17). "
                "En RUN03, P21 en m\u00f3vil qued\u00f3 bloqueada porque el bot\u00f3n \u00abEditar\u00bb de la tabla de productos estaba "
                "cubierto por otras filas (\u00absubtree intercepts pointer events\u00bb): mismo desborde de las tablas de Mi cuenta.",
         impacto="En el tel\u00e9fono el estado y las acciones de los pedidos quedan fuera de la pantalla o se ven reducidos.",
         reproducir="Abrir Mi cuenta con sesi\u00f3n en un viewport de 412 px.",
         esperado="Ancho del documento \u2264 412 px.",
         causa="Confirmada midiendo cada elemento: la tabla ya se desplazaba dentro de su contenedor, pero el texto oculto "
               "\u00abAcciones\u00bb del encabezado (position: absolute) tomaba como referencia la p\u00e1gina y no el contenedor, y la ensanchaba a 654 px.",
         correccion="El contenedor de la tabla pasa a position: relative y .visually-hidden usa margin \u22121px, sin borde ni relleno "
                    "(patr\u00f3n est\u00e1ndar de texto solo para lectores de pantalla). La tabla sigue desplaz\u00e1ndose dentro de su panel.",
         archivos="chocomania-frontend/css/styles.css"),
]
