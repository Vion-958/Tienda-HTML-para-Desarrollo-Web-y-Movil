// Genera docs/INFORME_EVALUACION_3.docx con el formato de informe de la facultad.
// Uso: node validacion/informe.js [paginas.json]  (paginas.json lo crea validacion/paginar.py)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, AlignmentType,
  HeadingLevel, LevelFormat, ImageRun, Footer, PageNumber, NumberFormat, BorderStyle, TabStopType, PageBreak, LineRuleType,
} = require("docx");

const RAIZ = path.resolve(__dirname, "..");
const d = JSON.parse(fs.readFileSync(path.join(RAIZ, "docs", "informe_datos.json"), "utf8"));
const figs = JSON.parse(fs.readFileSync(path.join(RAIZ, "docs", "figuras", "figuras.json"), "utf8"));
const PAGINAS = process.argv[2] && fs.existsSync(process.argv[2]) ? JSON.parse(fs.readFileSync(process.argv[2], "utf8")) : {};
const ANCHO = 9406; // carta, margenes de 2,5 cm
const FUENTE = "Fuente: Elaborado por el estudiante de acuerdo con el proyecto.";
const LETRA = "Times New Roman";

// --- texto

function runs(texto, base = {}) {
  return String(texto).split(/(\*\*[^*]+\*\*|`[^`]+`)/).filter(Boolean).map((t) => {
    if (t.startsWith("**")) return new TextRun({ ...base, text: t.slice(2, -2), bold: true });
    if (t.startsWith("`")) return new TextRun({ ...base, text: t.slice(1, -1), font: "Courier New", size: 20 });
    return new TextRun({ ...base, text: t });
  });
}
const p = (texto) => new Paragraph({ children: runs(texto) });
const vineta = (texto) => new Paragraph({ numbering: { reference: "vinetas", level: 0 }, spacing: { after: 80 }, children: runs(texto) });
const numerada = (texto, ref) => new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { after: 80 }, children: runs(texto) });

// --- titulos numerados y registro para los indices

const indice = { contenido: [], tablas: [], figuras: [] };
let cap = 0, sub = 0, ntab = 0, nfig = 0;
function h1(t) {
  cap += 1; sub = 0; ntab = 0; nfig = 0;
  const texto = `${cap}. ${t.toUpperCase()}`;
  indice.contenido.push({ texto, nivel: 1 });
  return new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(texto)] });
}
function h2(t) {
  sub += 1;
  const texto = `${cap}.${sub}. ${t}`;
  indice.contenido.push({ texto, nivel: 2 });
  return new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(texto)] });
}

// --- tablas y figuras con su leyenda

function tabla(titulo, columnas, filas, anchos, opc = {}) {
  ntab += 1;
  const rotulo = `Tabla ${cap}.${ntab} \u201c${titulo}\u201d.`;
  indice.tablas.push({ texto: rotulo });
  const total = anchos.reduce((a, b) => a + b, 0);
  const w = anchos.map((x) => Math.round((x * ANCHO) / total));
  w[w.length - 1] += ANCHO - w.reduce((a, b) => a + b, 0);
  const borde = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
  const bordes = { top: borde, bottom: borde, left: borde, right: borde };
  const tam = opc.tam || 20;
  const celda = (t, i, cabecera) => new TableCell({
    width: { size: w[i], type: WidthType.DXA }, borders: bordes,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    shading: cabecera ? { type: ShadingType.CLEAR, fill: "D9D9D9", color: "auto" } : undefined,
    children: String(t ?? "").split("\n").map((linea) => new Paragraph({
      spacing: { after: 0, line: 240, lineRule: LineRuleType.AUTO }, alignment: AlignmentType.LEFT,
      children: runs(linea, { size: tam, bold: cabecera || undefined }),
    })),
  });
  return [
    new Paragraph({ style: "Leyenda", keepNext: true, spacing: { before: 120, after: 80 }, children: [new TextRun(rotulo)] }),
    new Table({
      width: { size: ANCHO, type: WidthType.DXA }, columnWidths: w,
      rows: [new TableRow({ tableHeader: true, cantSplit: true, children: columnas.map((c, i) => celda(c, i, true)) }),
        ...filas.map((f) => new TableRow({ cantSplit: true, children: f.map((c, i) => celda(c, i, false)) }))],
    }),
    new Paragraph({ style: "Fuente", spacing: { before: 40, after: 480 }, children: [new TextRun(opc.fuente || FUENTE)] }),
  ];
}

function figura(ruta, titulo, ancho, fuente) {
  nfig += 1;
  const rotulo = `Figura ${cap}.${nfig} \u201c${titulo}\u201d.`;
  indice.figuras.push({ texto: rotulo });
  const datos = fs.readFileSync(ruta);
  let w, h;
  if (ruta.endsWith(".png")) [w, h] = [datos.readUInt32BE(16), datos.readUInt32BE(20)];
  else ({ w, h } = tamJpeg(datos));
  const alto = Math.round((ancho * h) / w);
  const max = 660;
  const [aw, ah] = alto > max ? [Math.round((ancho * max) / alto), max] : [ancho, alto];
  return [
    new Paragraph({ style: "Leyenda", keepNext: true, spacing: { before: 120, after: 80 }, children: [new TextRun(rotulo)] }),
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { after: 40 },
      children: [new ImageRun({ type: ruta.endsWith(".png") ? "png" : "jpg", data: datos, transformation: { width: aw, height: ah } })] }),
    new Paragraph({ style: "Fuente", spacing: { after: 480 }, children: [new TextRun(fuente || FUENTE)] }),
  ];
}

function tamJpeg(buf) {
  let i = 2;
  while (i < buf.length) {
    const marca = buf[i + 1], largo = buf.readUInt16BE(i + 2);
    if (marca >= 0xc0 && marca <= 0xc3) return { h: buf.readUInt16BE(i + 5), w: buf.readUInt16BE(i + 7) };
    i += 2 + largo;
  }
  throw new Error("JPEG sin dimensiones");
}

// --- datos

const ind0 = d.indicadores["v3.0"], ind1 = d.indicadores["v3.1"];
const runs31 = d.runs.filter((r) => r.version === "v3.1");
const listaRuns = (rs) => rs.map((r) => r.run).join(" y ");
const pct = (x) => (x === null || x === undefined ? "no calculable" : `${String(x).replace(".", ",")} %`);
const huella = (v) => d.huellas[v] || "\u2014";
const cons1 = d.consolidado_final, cons0 = d.consolidado_base;
const reg = Object.fromEntries(d.regresiones.map((g) => [g.id, g]));
const r2 = (g) => (g ? `${g.aprobada} de ${g.casos.length}` : "\u2014");
const cadena = d.cadena_ejemplo;
const fig = (eid) => figs.find((f) => f.evidencia === eid);
const estados = (ids) => ids.map((x) => `${x} ${cons1[x].estado}`).join(", ");

const TITULOS_INC = {
  INC01: "Cat\u00e1logo con datos locales cuando inventory falla", INC02: "Pedido duplicado al reintentar",
  INC03: "Pago pendiente despu\u00e9s de cancelar", INC04: "Sesi\u00f3n vencida en Mis datos", INC05: "Desborde de Mi cuenta en m\u00f3vil",
};

// --- cuerpo

const cuerpo = [];
const add = (...x) => cuerpo.push(...x.flat());

add(h1("Introducci\u00f3n"),
  p("El presente documento corresponde a la Evaluaci\u00f3n de la Unidad 3 del curso Desarrollo Web y M\u00f3vil y trata sobre la integraci\u00f3n frontend\u2013backend y la validaci\u00f3n basada en evidencias de la tienda en l\u00ednea ChocoMan\u00eda (Caso 25, chocolater\u00eda de chocolates artesanales). El trabajo parte de la entrega de la Semana 16, en la que todos los servicios le\u00edan sus secretos desde Vault y guardaban sus datos en PostgreSQL, y la lleva a una versi\u00f3n final validada desde la interfaz."),
  p("El objetivo no es solo que los flujos funcionen, sino demostrarlo: cada resultado debe poder seguirse desde la pantalla hasta el contrato de la API, los registros de los servicios y los datos persistidos. Para ello se definieron criterios de aceptaci\u00f3n observables antes de ejecutar, se construy\u00f3 un ejecutor que recorre las pruebas en el navegador y guarda evidencias numeradas, y se registraron las fallas encontradas, su correcci\u00f3n y su nueva ejecuci\u00f3n."),
  p("El documento se organiza en los siguientes cap\u00edtulos: el caso, el alcance y la l\u00ednea base; los criterios y protocolos de prueba; la integraci\u00f3n incremental, incluida la integraci\u00f3n con Webpay Plus; la ejecuci\u00f3n y sus evidencias; las incidencias y correcciones; los resultados e indicadores; las conclusiones; y los entregables con las instrucciones para reproducir la validaci\u00f3n. Los anexos contienen los protocolos manuales y capturas de las evidencias."));

add(h1("Resumen"),
  p(`Se definieron 16 flujos, 3 recorridos cr\u00edticos, ${Object.keys(d.criterios).length} criterios de aceptaci\u00f3n y ${d.fichas.length} fichas de prueba antes de la primera ejecuci\u00f3n. Cada prueba se ejecut\u00f3 desde el frontend, en escritorio (1366\u00d7768) y en m\u00f3vil emulado (Pixel 7), contra los servicios reales y una base PostgreSQL. Cada ejecuci\u00f3n parti\u00f3 de un estado inicial controlado.`),
  p(`La l\u00ednea base v3.0 aprob\u00f3 ${ind0.aprobadas} de ${ind0.aprobadas + ind0.fallidas} pruebas ejecutadas y dej\u00f3 al descubierto ${d.incidencias.length} fallas reales. Tras corregirlas, la versi\u00f3n v3.1 aprob\u00f3 ${ind1.aprobadas} de ${ind1.aprobadas + ind1.fallidas} pruebas en dos ejecuciones independientes (${listaRuns(runs31)}). Adem\u00e1s se integr\u00f3 Webpay Plus en el ambiente de integraci\u00f3n de Transbank. A continuaci\u00f3n, en la Tabla 2.1 se resumen los indicadores de ambas versiones.`),
  tabla("Indicadores por versi\u00f3n", ["Indicador", "v3.0 (l\u00ednea base)", "v3.1 (final)"], [
    ["Pruebas aprobadas / ejecutadas", `${ind0.aprobadas} / ${ind0.aprobadas + ind0.fallidas}`, `${ind1.aprobadas} / ${ind1.aprobadas + ind1.fallidas}`],
    ["Aprobaci\u00f3n observada", pct(ind0.aprobacion_observada), pct(ind1.aprobacion_observada)],
    ["Ejecuci\u00f3n del plan", pct(ind0.ejecucion_plan), pct(ind1.ejecucion_plan)],
    ["Requisitos demostrados", `${ind0.requisitos_demostrados} de 12 (${pct(ind0.logro_demostrado)})`, `${ind1.requisitos_demostrados} de 12 (${pct(ind1.logro_demostrado)})`],
    ["Regresi\u00f3n automatizada", `${r2(reg.REG01)} (PostgreSQL)`, `${r2(reg.REG02)} (PostgreSQL); ${r2(reg.REG03)} y ${reg.REG03 ? reg.REG03.omitida : 0} omitidas (SQLite)`],
  ], [40, 25, 35]),
  p(`Quedan fuera de lo demostrado la interoperabilidad real con Transbank (la prueba P18 requiere internet y se ejecuta de forma manual), el comportamiento con HashiCorp Vault dentro de Docker (las ejecuciones usaron un Vault compatible), los dispositivos f\u00edsicos y la concurrencia masiva. Por eso el requisito de pago con tarjeta queda como parcialmente demostrado.`));

add(h1("Caso, alcance y l\u00ednea base"),
  h2("Caso y equipo"),
  p("ChocoMan\u00eda es una tienda en l\u00ednea de chocolates artesanales con cat\u00e1logo, carrito, pago con tarjeta o transferencia, pedidos especiales, contacto y un panel de administraci\u00f3n de productos, pedidos y solicitudes. El equipo est\u00e1 formado por un integrante, Vicente Ignacio Ortega Nobizelli, responsable de todos los flujos, pruebas, correcciones y documentos."),
  h2("Versi\u00f3n inicial"),
  p(`La versi\u00f3n inicial (v3.0) es la carpeta \u00abSemana 16\u00bb del repositorio, commit 52b1460 (origin/main, 23 de noviembre de 2026). Su huella de c\u00f3digo es ${huella("v3.0")}: un SHA-256 de los archivos del sistema (servicios, frontend, compose y dependencias) que el ejecutor calcula en cada ejecuci\u00f3n, de modo que todo resultado se atribuye a una versi\u00f3n exacta. La versi\u00f3n final (v3.1) tiene la huella ${huella("v3.1")}.`),
  p("Al comenzar, todos los flujos llamaban al API Gateway real. Los problemas conocidos eran que el pago con tarjeta solo usaba un simulador propio, que el cat\u00e1logo ten\u00eda un respaldo local en PHP y que no exist\u00edan pruebas de interfaz en m\u00f3vil."),
  h2("Componentes reales, sandbox y dobles de prueba"),
  p("La Tabla 3.1 clasifica cada componente seg\u00fan su naturaleza en el entorno evaluado. Las decisiones de la Unidad 2 sobre anal\u00edtica y gRPC se mantienen: las llamadas internas son de solicitud-respuesta con mensajes peque\u00f1os, y el \u00fanico reporte (pedidos por estado) lo resuelve GraphQL."),
  tabla("Componentes del entorno evaluado", ["Componente", "Tipo", "Detalle"], d.componentes, [26, 28, 46]),
  h2("Inventario de flujos"),
  p("La Tabla 3.2 resume los 16 flujos del caso con su requisito, rol, servicios, criticidad y estado inicial. La justificaci\u00f3n del riesgo, los datos afectados y la dependencia externa de cada flujo est\u00e1n en la hoja \u00abInventario de flujos\u00bb de la matriz de trazabilidad."),
  tabla("Inventario de flujos", ["ID", "Req.", "Objetivo", "Rol", "Servicios", "Criticidad", "Estado inicial"],
    d.flujos.map((f) => [f.id, f.requisito, f.objetivo, f.rol, f.servicios, f.criticidad, f.estado]), [6, 7, 20, 12, 31, 9, 15], { tam: 18 }),
  h2("Recorridos cr\u00edticos"),
  p("Se eligieron tres recorridos cr\u00edticos que en conjunto cubren lectura de informaci\u00f3n, cambio de estado persistente, acceso protegido y los subsistemas inventory, orders, clients y payments (Tabla 3.3)."),
  tabla("Recorridos cr\u00edticos", ["Recorrido", "Flujos", "Cubre", "Servicios", "Motivo"],
    d.recorridos.map((r) => [`${r.id} ${r.nombre}`, r.flujos, r.cubre, r.servicios, r.motivo]), [15, 12, 25, 22, 26]),
  h2("Arquitectura y recorrido de las solicitudes"),
  p("La Figura 3.1 muestra los componentes de la versi\u00f3n v3.1 y la Figura 3.2 el recorrido de una compra con pago, desde el navegador hasta la confirmaci\u00f3n con Webpay y la persistencia en PostgreSQL."),
  figura(path.join(RAIZ, "docs/diagramas/componentes_v3_1.png"), "Componentes de ChocoMan\u00eda v3.1", 620),
  figura(path.join(RAIZ, "docs/diagramas/recorrido_compra_v3_1.png"), "Recorrido de una compra con Webpay Plus", 620),
  h2("Entorno reproducible"),
  p("La Tabla 3.4 describe los entornos, la configuraci\u00f3n sin secretos, las cuentas ficticias por rol y la forma de restaurar el estado inicial."),
  tabla("Ficha del entorno", ["Aspecto", "Detalle"], Object.entries(d.entorno), [28, 72]));

add(h1("Criterios y protocolos de prueba"),
  h2("Criterios de aceptaci\u00f3n"),
  p("Los criterios se fijaron antes de la primera ejecuci\u00f3n (protocolo 1.0). Cada uno describe lo que debe verse en la interfaz, el contrato esperado (c\u00f3digo y cuerpo de la respuesta) y el efecto permitido sobre los datos. Los cambios posteriores del protocolo solo agregaron pruebas, sin modificar criterios existentes. La Tabla 4.1 los presenta."),
  tabla("Criterios de aceptaci\u00f3n", ["ID", "Criterio"], Object.entries(d.criterios).sort(), [8, 92], { tam: 18 }),
  h2("Verificaci\u00f3n independiente de los datos"),
  p("Para no depender de lo que muestra la pantalla, cada prueba consulta PostgreSQL directamente antes y despu\u00e9s de la acci\u00f3n (stock, pedidos visibles, pagos, reservas y perfil), hace una lectura autorizada posterior en una sesi\u00f3n nueva y, en los flujos de compra, re\u00fane los registros de orders, inventory y payments asociados al mismo X-Request-ID."),
  h2("Escenarios de los recorridos cr\u00edticos"),
  p("Cada recorrido cr\u00edtico tiene al menos un escenario de \u00e9xito, uno de rechazo y uno de l\u00edmite o recuperaci\u00f3n, elegidos seg\u00fan el riesgo que representan (Tabla 4.2)."),
  tabla("Escenarios por recorrido cr\u00edtico", ["Recorrido", "\u00c9xito", "Rechazo", "L\u00edmite o recuperaci\u00f3n", "Riesgo"], [
    ["RC1 Comprar y pagar", "P01", "P02 (stock agotado por otro cliente)", "P03 pago rechazado; P04 respuesta perdida; P05 y P06 inventory ca\u00eddo", "Dinero y stock: duplicados, reservas hu\u00e9rfanas, datos falsos en el cat\u00e1logo"],
    ["RC2 Mis pedidos y cancelaci\u00f3n", "P07, P08", "P09 pedido ajeno; P11 GraphQL abusivo", "P10 payments ca\u00eddo", "Acceso a pedidos ajenos y datos parciales mostrados como completos"],
    ["RC3 Perfil y acceso", "P12", "P13 correo ajeno; P14 sesi\u00f3n vencida; P15 rol sin permiso", "P16 clients ca\u00eddo", "Datos personales y funciones de administraci\u00f3n"],
  ], [16, 9, 25, 26, 24]),
  h2("Fichas de prueba"),
  p("La Tabla 4.3 resume las fichas. El procedimiento paso a paso, la verificaci\u00f3n y la restauraci\u00f3n de cada una est\u00e1n en la hoja \u00abFichas de prueba\u00bb de la matriz."),
  tabla("Fichas de prueba", ["Prueba", "Tipo", "Criterio", "Flujo", "Precondiciones y preparaci\u00f3n del fallo", "Resultado esperado"],
    d.fichas.map((f) => [f.id, f.tipo, f.criterio, f.flujo, f.precondiciones, f.esperado]), [7, 12, 8, 9, 30, 34], { tam: 17 }),
  h2("Objetivos de rendimiento"),
  p("Los objetivos de rendimiento se fijaron antes de medir y son los mismos de la Unidad 2, pensados para 20 clientes simult\u00e1neos en fechas especiales, todo en una m\u00e1quina (Tabla 4.4). Por eso no permiten concluir nada sobre producci\u00f3n."),
  tabla("Objetivos de rendimiento", ["Escenario", "p95 objetivo", "Errores m\u00e1ximos"], d.rendimiento_objetivos.map((r) => [r.escenario, `${r.objetivo_p95_ms} ms`, r.errores_max]), [50, 25, 25]),
  h2("Versiones del protocolo y consolidaci\u00f3n"),
  p(`La Tabla 4.5 registra las versiones del protocolo. Para resumir las repeticiones se fij\u00f3 la siguiente regla: ${d.regla}`),
  tabla("Versiones del protocolo", ["Versi\u00f3n", "Fecha", "Cambio", "Pruebas a repetir"], d.cambios_protocolo, [9, 12, 49, 30]));

add(h1("Integraci\u00f3n incremental"),
  h2("Contratos entre el frontend y el Gateway"),
  p(`El script validacion/contratos.py compara las ${d.contratos.length} llamadas de js/api.js con la tabla de rutas del Gateway; todas tienen una ruta publicada (${d.contratos.filter((c) => c.coincide).length} de ${d.contratos.length}). Las diferencias de comportamiento, como el respaldo local, la falta de idempotencia o un 401 sin tratar, aparecieron reci\u00e9n al ejecutar los recorridos y se registraron como incidencias.`),
  h2("Bit\u00e1cora de incrementos"),
  p("La Tabla 5.1 resume los incrementos con su versi\u00f3n, la diferencia encontrada, el cambio realizado y la prueba asociada."),
  tabla("Bit\u00e1cora de integraci\u00f3n", ["ID", "Versi\u00f3n", "Flujo", "Diferencia encontrada", "Cambio", "Prueba", "Estado"],
    d.bitacora.map((b) => [b.id, b.version, b.flujo, b.diferencia, b.cambio, b.prueba, b.estado]), [6, 10, 8, 25, 30, 13, 8], { tam: 17 }),
  h2("Recuperaci\u00f3n de secretos"),
  p("En cada solicitud el Gateway registra qu\u00e9 credencial de Vault usa (por ejemplo, \u00abenruta a orders \u2026 con la credencial token_orders de Vault secret/gateway v1\u00bb) y cada backend registra si la credencial del llamador qued\u00f3 verificada contra su propio secreto. Los registros de cada prueba muestran esa cadena sin exponer ning\u00fan valor."),
  h2("GraphQL con una pantalla real"),
  p("La pantalla \u00abMis pedidos\u00bb agrega orders, payments, inventory y clients en una sola consulta GraphQL. P07 compara la pantalla, la respuesta GraphQL y la base; P10 detiene payments y comprueba que la pantalla advierte datos incompletos; P11 comprueba el l\u00edmite de alias y el rechazo de una operaci\u00f3n de administrador desde una sesi\u00f3n de cliente."),
  h2("Integraci\u00f3n con Webpay Plus"),
  p("payments crea la transacci\u00f3n en Transbank (POST, API REST v1.2) con el c\u00f3digo de comercio y la llave guardados en Vault. El navegador llega al formulario de Webpay con un POST que lleva token_ws. Al volver, el retorno S23/S24 del Gateway llama a payments, que confirma con Transbank (PUT). El pago se marca aprobado solo si el estado es AUTHORIZED, el response_code es 0 y el monto y la orden coinciden con el pago guardado. Un retorno repetido no vuelve a confirmar, y si el cliente anula, el pedido queda pendiente con la opci\u00f3n \u00abPagar\u00bb."),
  p("En docker compose el proveedor por defecto es Webpay (PASARELA_PROVEEDOR=webpay). Las pruebas autom\u00e1ticas usan SandboxPay, porque el formulario de Transbank no se puede automatizar sin internet. El cableado completo se prob\u00f3 contra un doble del contrato (pruebas W01 a W04), y la integraci\u00f3n real queda en la prueba manual P18."),
  h2("Regresi\u00f3n antes de continuar"),
  p(`Despu\u00e9s de las correcciones se ejecut\u00f3 la suite automatizada completa: ${r2(reg.REG02)} pruebas aprobadas con PostgreSQL (REG02) y ${r2(reg.REG03)} con SQLite (REG03). En SQLite se omiten ${reg.REG03 ? reg.REG03.omitida : 0} pruebas exclusivas de PostgreSQL. La l\u00ednea base aprobaba ${r2(reg.REG01)} (REG01).`));

add(h1("Ejecuci\u00f3n y evidencias"),
  h2("Ejecuciones realizadas"),
  p(`La Tabla 6.1 lista las ejecuciones del protocolo. Navegador: ${d.runs[0] ? d.runs[0].navegador : "\u2014"}. Viewports: ${d.runs[0] ? d.runs[0].viewports : "\u2014"}. El m\u00f3vil es emulado, no un dispositivo f\u00edsico. Zona horaria: America/Santiago. Antes de la primera prueba de cada ejecuci\u00f3n, el ejecutor recrea las bases con los datos ficticios y genera secretos nuevos en Vault.`),
  tabla("Ejecuciones del protocolo", ["Ejecuci\u00f3n", "Versi\u00f3n", "Huella", "Entorno", "Inicio", "Pruebas \u00d7 viewports", "Aprob.", "Fall.", "Bloq.", "Evid."],
    d.runs.map((r) => [r.run, r.version, r.huella, r.entorno.split(" ")[0], r.inicio.replace("T", " ").slice(0, 16), `${r.pruebas} \u00d7 ${r.resultados / r.pruebas}`,
      r.aprobadas, r.fallidas, r.bloqueadas, r.evidencias]), [10, 8, 14, 7, 17, 12, 8, 7, 7, 8], { tam: 18 }),
  h2("Evidencia que se guarda por prueba"),
  p("En evidencias/<RUN>/<Pxx>-<viewport>/ se guardan las capturas de pantalla completas (captura_NN.png); red.json, con cada solicitud al Gateway (m\u00e9todo, ruta, estado, X-Request-ID y cuerpos enviados y recibidos, sin contrase\u00f1as, tokens ni cookies); logs.txt, con las l\u00edneas de todos los servicios que contienen esos X-Request-ID o el n\u00famero de pedido o de pago; base_de_datos.json, con cada consulta y su resultado; y resultado.json, con lo esperado, lo observado y las verificaciones. El archivo evidencias/<RUN>/indice_evidencias.csv numera todo como RUNxx-Ennn."),
  p("Las capturas se comprimieron sin p\u00e9rdida con oxipng para reducir el tama\u00f1o del paquete, sin cambiar los p\u00edxeles. Ning\u00fan resultado se edit\u00f3: los fallos de v3.0 se conservan tal como se registraron."),
  h2("Cobertura de los escenarios m\u00ednimos"),
  tabla("Cobertura de los escenarios m\u00ednimos", ["\u00c1mbito", "Pruebas", "Resultado en v3.1"], [
    ["Funcionalidad y datos", "P01, P07, P08, P12 (persistencia al recargar y en sesi\u00f3n nueva)", estados(["P01", "P07", "P08", "P12"])],
    ["Reglas del negocio", "P02 (stock), P04 (reintento sin duplicar), P13 (correo \u00fanico), P20 (transici\u00f3n inv\u00e1lida)", estados(["P02", "P04", "P13", "P20"])],
    ["Identidad y permisos", "P09 (recurso ajeno), P14 (sin sesi\u00f3n y sesi\u00f3n vencida), P15 (rol sin permiso), P21 (visitante)", estados(["P09", "P14", "P15", "P21"])],
    ["Fallo y recuperaci\u00f3n", "P05, P06 (inventory), P10 (payments), P16 (clients)", estados(["P05", "P06", "P10", "P16"])],
    ["GraphQL", "P07 (agregaci\u00f3n), P10 (error parcial), P11 (l\u00edmite y rol)", estados(["P07", "P10", "P11"])],
    ["Servicios condicionales", "Anal\u00edtica y gRPC no aplican (decisiones de la Unidad 2)", "\u2014"],
    ["Frontend responsivo", "Todas en 1366\u00d7768 y Pixel 7; P17 mide desbordes", estados(["P17"])],
  ], [20, 48, 32]));
if (cadena) {
  add(h2(`Ejemplo de cadena probatoria: ${cadena.prueba} en ${cadena.run}`),
    p(`Lo que vio el cliente qued\u00f3 en las capturas ${cadena.capturas.map((c) => c.split(" ")[0]).join(", ")}. La solicitud POST /api/orders respondi\u00f3 ${cadena.estado_pedido} con el pedido #${cadena.pedido} y el X-Request-ID ${cadena.rid} (evidencia ${cadena.ev_red}). La Tabla 6.3 muestra lo que hicieron los servicios con ese identificador (evidencia ${cadena.ev_logs}) y la Tabla 6.4 lo que qued\u00f3 en la base (evidencia ${cadena.ev_bd}).`),
    tabla(`Registros de los servicios para ${cadena.run} ${cadena.prueba}`, ["Servicio y l\u00ednea de registro"], cadena.lineas.map((l) => [l]), [100], { tam: 16 }),
    tabla(`Estado de la base tras ${cadena.run} ${cadena.prueba}`, ["Consulta", "Resultado"], cadena.bd, [35, 65], { tam: 17 }),
    p(`Esta cadena permite afirmar que, en ${cadena.run}, el pedido #${cadena.pedido} se cre\u00f3 desde la pantalla, que el Gateway valid\u00f3 la sesi\u00f3n con el Auth Service antes de enrutar, que orders e inventory verificaron sus credenciales de Vault y que el pedido, la reserva y el pago quedaron en PostgreSQL de forma coherente con lo que mostr\u00f3 la pantalla. No permite concluir nada sobre otros entornos ni sobre carga concurrente.`));
}

add(h1("Incidencias y correcciones"),
  p(`La ejecuci\u00f3n de la l\u00ednea base revel\u00f3 ${d.incidencias.length} fallas reales. La Tabla 7.1 resume cada una con su causa confirmada, la correcci\u00f3n aplicada y su estado final.`),
  tabla("Incidencias", ["ID", "Prueba", "Prioridad", "S\u00edntoma", "Causa confirmada", "Correcci\u00f3n", "Estado"],
    d.incidencias.map((i) => [i.id, i.prueba, i.prioridad, i.sintoma, i.causa, i.correccion, i.estado_final]), [7, 7, 8, 22, 24, 24, 8], { tam: 17 }),
  ...d.incidencias.flatMap((i) => [h2(`${i.id}: ${TITULOS_INC[i.id] || i.prueba}`),
    p(`Impacto: ${i.impacto}`),
    p(`Evidencia de origen en v3.0: ${i.origen.join("; ")}.`),
    p(`Nueva ejecuci\u00f3n en v3.1: ${i.nueva_ejecucion.join("; ") || "pendiente"}.`),
    p(`Archivos modificados: ${i.archivos}.`)]),
  h2("Estado final"),
  p(d.incidencias.some((i) => i.estado_final !== "Cerrada")
    ? `Quedan abiertas: ${d.incidencias.filter((i) => i.estado_final !== "Cerrada").map((i) => i.id).join(", ")}.`
    : "No quedan incidencias abiertas de las detectadas. Los resultados de v3.0 se conservan sin cambios en evidencias/RUN01, RUN02 y RUN03, y las ejecuciones de v3.1 est\u00e1n en carpetas separadas. El Anexo C muestra capturas de algunas fallas antes y despu\u00e9s de la correcci\u00f3n."));

add(h1("Resultados, indicadores y an\u00e1lisis"),
  h2("Resultados por prueba"),
  p(`La Tabla 8.1 muestra el resultado consolidado de cada prueba en cada versi\u00f3n. En v3.1 hubo ${ind1.aprobadas} pruebas aprobadas, ${ind1.fallidas} fallidas, ${ind1.bloqueadas} bloqueadas y ${ind1.no_ejecutadas} no ejecutada (P18, manual), sin resultados intermitentes. Cada prueba se ejecut\u00f3 dos veces en cada viewport (${listaRuns(runs31)}). En v3.0, P21 en m\u00f3vil qued\u00f3 bloqueada porque el bot\u00f3n \u00abEditar\u00bb estaba cubierto por otras filas, lo que se atribuy\u00f3 a la incidencia INC05.`),
  tabla("Resultado consolidado por prueba", ["Prueba", "Criterio", "v3.0", "v3.1"], d.fichas.map((f) => [f.id, f.criterio, cons0[f.id].estado, cons1[f.id].estado]), [16, 16, 34, 34], { tam: 18 }),
  h2("Indicadores"),
  p("La Tabla 8.2 presenta los indicadores. Las cifras de cada versi\u00f3n se calculan solo con sus propias ejecuciones y no se suman entre s\u00ed. En v3.0 no se ejecut\u00f3 P18 porque Webpay no exist\u00eda. Los porcentajes describen lo observado en el entorno E1 y no son una probabilidad de \u00e9xito en producci\u00f3n."),
  tabla("Indicadores", ["Indicador", "Definici\u00f3n", "v3.0", "v3.1"], [
    ["Cobertura del dise\u00f1o", "Requisitos con criterios y pruebas / requisitos en alcance", `${ind0.requisitos_con_diseno}/12 = ${pct(ind0.cobertura_diseno)}`, `${ind1.requisitos_con_diseno}/12 = ${pct(ind1.cobertura_diseno)}`],
    ["Ejecuci\u00f3n del plan", "Pruebas con resultado aprobado o fallido / planificadas", `${ind0.aprobadas + ind0.fallidas}/${ind0.planificadas} = ${pct(ind0.ejecucion_plan)}`, `${ind1.aprobadas + ind1.fallidas}/${ind1.planificadas} = ${pct(ind1.ejecucion_plan)}`],
    ["Aprobaci\u00f3n observada", "Pruebas aprobadas / ejecutadas", `${ind0.aprobadas}/${ind0.aprobadas + ind0.fallidas} = ${pct(ind0.aprobacion_observada)}`, `${ind1.aprobadas}/${ind1.aprobadas + ind1.fallidas} = ${pct(ind1.aprobacion_observada)}`],
    ["Logro demostrado", "Requisitos con todos sus criterios cumplidos y evidencia suficiente / en alcance", `${ind0.requisitos_demostrados}/12 = ${pct(ind0.logro_demostrado)}`, `${ind1.requisitos_demostrados}/12 = ${pct(ind1.logro_demostrado)}`],
  ], [20, 42, 19, 19]),
  h2("Diferencias que afectan flujos completos"),
  p("En v3.0, P04 (pedido duplicado) y P08 (pago no anulado) afectaban el flujo completo de compra y cancelaci\u00f3n, con efectos en los datos. P05 afectaba lo que el cliente ve\u00eda del cat\u00e1logo cuando fallaba una dependencia. P14 y P17 se limitaban a condiciones espec\u00edficas (sesi\u00f3n vencida y pantallas angostas) y no causaban modificaciones indebidas."));
if (d.carga) {
  add(h2("Rendimiento"),
    p(`${d.carga.condiciones} Se midi\u00f3 una sola vez sobre v3.1 en E1, as\u00ed que solo indica que, con esa carga y en esa m\u00e1quina, se cumplen los objetivos fijados (Tabla 8.3).`),
    tabla("Medici\u00f3n de rendimiento", ["Escenario", "Throughput (req/s)", "p50 ms", "p95 ms", "Errores", "Objetivo p95", "Cumple"], d.carga.filas, [28, 15, 10, 10, 10, 14, 13]));
}
add(h2("Amenazas a la validez"),
  ...[
    "**Entorno local (E1):** todos los servicios corren en una m\u00e1quina y la red entre servicios es local.",
    "**Vault compatible:** E1 usa vault-local, que implementa la API HTTP de Vault (KV v2, pol\u00edticas y tokens). El compose usa HashiCorp Vault 1.17, que no se ejecut\u00f3 en estas corridas.",
    "**M\u00f3vil emulado:** Playwright con el perfil Pixel 7, que no equivale a un dispositivo f\u00edsico.",
    "**Datos peque\u00f1os y ficticios:** 15 productos y pocos pedidos; no se prob\u00f3 concurrencia masiva en los recorridos.",
    "**Pasarela:** SandboxPay y el doble de Webpay se escribieron seg\u00fan el contrato; solo P18 demuestra interoperabilidad con Transbank.",
    "**Observador:** quien implement\u00f3 los flujos tambi\u00e9n defini\u00f3 y ejecut\u00f3 las pruebas. Para reducir el sesgo, los criterios se fijaron antes de ejecutar y los resultados los registra un script sin interpretaci\u00f3n manual.",
    "**Preparaci\u00f3n de fallos:** detener un proceso o descartar una respuesta en el navegador aproxima, pero no reproduce, todas las fallas reales de red.",
  ].map(vineta));

add(h1("Conclusiones"),
  p("La Tabla 9.1 resume, por requisito, el respaldo obtenido en v3.1, el resultado y la pr\u00f3xima acci\u00f3n."),
  tabla("Conclusiones por requisito", ["Requisito", "Respaldo (v3.1)", "Resultado", "Riesgo y pr\u00f3xima acci\u00f3n"],
    d.conclusiones.map((c) => [`${c.requisito}: ${d.requisitos.find((r) => r.id === c.requisito).texto}`, c.respaldo, c.resultado, `${c.riesgo} ${c.accion}`]), [24, 36, 15, 25], { tam: 17 }),
  p(`En el recorrido **Comprar y pagar**, en las ejecuciones ${listaRuns(runs31)} de v3.1 la compra se completa desde la pantalla, con persistencia coherente en orders, inventory y payments. Adem\u00e1s, rechaza el stock insuficiente, no duplica pedidos ante un reintento y se recupera cuando inventory vuelve. El pago real con Transbank queda pendiente de P18.`),
  p("En el recorrido **Mis pedidos y cancelaci\u00f3n**, la pantalla, GraphQL y la base muestran el mismo estado. La cancelaci\u00f3n devuelve el stock y anula el pago en payments, un pedido ajeno no se revela y la ca\u00edda de payments se advierte en la pantalla."),
  p("En el recorrido **Perfil y acceso protegido**, los datos personales se guardan y persisten. El correo de otro cliente, la sesi\u00f3n vencida y el rol sin permiso se rechazan sin modificar datos, y la ca\u00edda de clients se informa sin perder lo escrito."),
  p(`En s\u00edntesis, en el entorno E1 y con la versi\u00f3n v3.1 (huella ${huella("v3.1")}), ${ind1.requisitos_demostrados} de 12 requisitos quedaron demostrados con evidencia trazable y ${ind1.parciales} parcialmente. Las 5 fallas encontradas en la l\u00ednea base se corrigieron y su prueba se repiti\u00f3 con resultado aprobado. No se afirma que el sistema est\u00e9 listo para producci\u00f3n ni que sea totalmente seguro, porque no se probaron TLS, carga concurrente masiva, dispositivos f\u00edsicos ni el proveedor de pagos real. Quedan pendientes las siguientes acciones:`),
  ...[
    "Ejecutar P18 (Webpay real) en E2 y registrar sus evidencias.",
    "Repetir el protocolo en E2 con `python validacion/ejecutar.py --entorno docker --run RUN06 --version v3.1`.",
    "Probar en al menos un tel\u00e9fono f\u00edsico con el protocolo manual responsivo (Anexo B).",
    "Subir v3.1 al repositorio y anotar el commit junto a la huella.",
  ].map(vineta));

add(h1("Entregables y reproducci\u00f3n"),
  p("La Tabla 10.1 indica d\u00f3nde se encuentra cada entregable dentro de la carpeta \u00abSemana 17 Evaluacion 3\u00bb."),
  tabla("Entregables", ["Entregable", "Ubicaci\u00f3n"], [
    ["Aplicaci\u00f3n integrada", "servicios/, chocomania-frontend/, docker-compose.yml, iniciar.py"],
    ["Informe", "docs/INFORME_EVALUACION_3.docx"],
    ["Matriz de trazabilidad (anexo editable)", "docs/matriz_trazabilidad.xlsx"],
    ["Paquete de evidencias", "evidencias/RUNxx (\u00edndice en indice_evidencias.csv) y evidencias/REGxx (junit.xml)"],
    ["Pruebas y reproducci\u00f3n", "validacion/ (protocolo, ejecutor, consolidaci\u00f3n) y pruebas/ (unitarias, integraci\u00f3n, navegador, Webpay y carga)"],
    ["Bit\u00e1cora, incidencias y versiones", "Hojas \u00abBit\u00e1cora\u00bb, \u00abIncidencias\u00bb y \u00abEntorno y versiones\u00bb de la matriz; validacion/registro_proceso.py"],
  ], [34, 66]),
  p("Para repetir la validaci\u00f3n en E2 se ejecutan, en orden, `python crear_env.py`, `docker compose up -d`, `pip install -r requirements-dev.txt`, `playwright install chromium`, `python validacion/ejecutar.py --entorno docker --run RUN06 --version v3.1` y `python validacion/consolidar.py`. El ejecutor restaura el estado inicial al empezar (docker compose down -v y up) y nunca escribe sobre una ejecuci\u00f3n anterior."));

add(h1("Anexos"),
  h2("Anexo A. Protocolo manual P18 (Webpay real)"),
  ...d.fichas.filter((f) => f.id === "P18").flatMap((f) => [
    p(`Precondiciones: ${f.precondiciones}`),
    ...f.procedimiento.map((x) => numerada(x, "pasos18")),
    p(`Resultado esperado: ${f.esperado}`),
    p(`Evidencia: ${f.verificacion}`),
  ]),
  h2("Anexo B. Protocolo manual responsivo"),
  p("Con el sistema en E2 y el tel\u00e9fono en la misma red Wi-Fi, se abre http://<IP-del-PC>:8000 y se recorren el cat\u00e1logo, el detalle, el carrito, Mi cuenta y Mis datos. En cada pantalla se anota si hay desplazamiento horizontal, si los botones principales se pueden tocar y si los mensajes de error se leen completos. El modelo, el navegador, las dimensiones y las capturas se registran como una ejecuci\u00f3n manual nueva (RUN con sufijo M)."),
  h2("Anexo C. Capturas de las evidencias"),
  p("Las figuras siguientes son recortes de capturas del paquete de evidencias; la captura completa est\u00e1 en el archivo indicado por su identificador."),
  ...figs.map((f) => figura(path.join(RAIZ, f.archivo), f.titulo, f.ancho > f.alto ? 620 : 440,
    `Fuente: evidencia ${f.evidencia}${f.recortada ? " (recorte superior de la captura)" : ""}.`)));

// --- indices (numeros de pagina calculados por paginar.py)

const TAB = [{ type: TabStopType.RIGHT, position: ANCHO }];
function entrada(texto, pagina, nivel = 1, negrita = true) {
  return new Paragraph({ tabStops: TAB, spacing: { after: 60, line: 276, lineRule: LineRuleType.AUTO }, indent: nivel === 2 ? { left: 360 } : undefined,
    alignment: AlignmentType.LEFT, children: [new TextRun({ text: texto, bold: negrita, size: 22 }), new TextRun({ text: `\t${pagina ?? ""}`, bold: negrita, size: 22 })] });
}
const tituloIndice = (t) => new Paragraph({ style: "TituloIndice", children: [new TextRun(t)] });
const frente = [
  tituloIndice("\u00cdNDICE DE CONTENIDOS"),
  entrada("\u00cdNDICE DE CONTENIDOS", PAGINAS["\u00cdNDICE DE CONTENIDOS"]),
  entrada("\u00cdNDICE DE FIGURAS", PAGINAS["\u00cdNDICE DE FIGURAS"]),
  entrada("\u00cdNDICE DE TABLAS", PAGINAS["\u00cdNDICE DE TABLAS"]),
  ...indice.contenido.map((e) => entrada(e.texto, PAGINAS[e.texto], e.nivel, true)),
  new Paragraph({ children: [new PageBreak()] }),
  tituloIndice("\u00cdNDICE DE FIGURAS"),
  ...indice.figuras.map((e) => entrada(e.texto, PAGINAS[e.texto], 1, false)),
  new Paragraph({ children: [new PageBreak()] }),
  tituloIndice("\u00cdNDICE DE TABLAS"),
  ...indice.tablas.map((e) => entrada(e.texto, PAGINAS[e.texto], 1, false)),
];
fs.writeFileSync(path.join(RAIZ, "docs", ".indice_informe.json"), JSON.stringify(
  { contenido: indice.contenido.map((e) => e.texto), figuras: indice.figuras.map((e) => e.texto), tablas: indice.tablas.map((e) => e.texto) }, null, 1));

// --- portada

const centrado = (t, opc = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0, line: 276, lineRule: LineRuleType.AUTO }, children: [new TextRun({ text: t, ...opc })] });
const blanco = (n = 1) => Array.from({ length: n }, () => new Paragraph({ spacing: { after: 0 }, children: [] }));
const logo = fs.readFileSync(path.join(RAIZ, "docs/diagramas/logo_unab.png"));
const portada = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 },
    children: [new ImageRun({ type: "png", data: logo, transformation: { width: 170, height: 143 } })] }),
  centrado("Facultad de Ingenier\u00eda", { size: 22 }), centrado("Desarrollo Web y M\u00f3vil", { size: 22 }),
  ...blanco(3),
  centrado("EVALUACI\u00d3N DE LA UNIDAD 3: INTEGRACI\u00d3N FRONTEND\u2013BACKEND Y VALIDACI\u00d3N BASADA EN EVIDENCIAS", { bold: true }),
  centrado("TIENDA EN L\u00cdNEA CHOCOMAN\u00cdA (CASO 25)", { bold: true }),
  ...blanco(3),
  centrado("Autor:", { size: 22 }), centrado("Vicente Ignacio Ortega Nobizelli", { size: 22 }),
  ...blanco(3),
  centrado("Profesor:", { size: 22 }), centrado("Ernesto Vivanco Tapia", { size: 22 }),
  ...blanco(3),
  centrado("Santiago, Chile", { size: 22 }), centrado("2026", { size: 22 }),
];

const pie = (fmt) => ({ default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
  children: [new TextRun({ children: [PageNumber.CURRENT], size: 22 })] })] }) });
const pagina = { size: { width: 12240, height: 15840 }, margin: { top: 1417, bottom: 1417, left: 1417, right: 1417, footer: 850 } };

const doc = new Document({
  creator: "Vicente Ignacio Ortega Nobizelli", title: "Evaluaci\u00f3n Unidad 3 \u2013 ChocoMan\u00eda",
  styles: {
    default: { document: { run: { font: LETRA, size: 24 }, paragraph: { spacing: { after: 200, line: 360, lineRule: LineRuleType.AUTO }, alignment: AlignmentType.JUSTIFIED } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: LETRA, size: 24, bold: true, color: "000000" },
        paragraph: { pageBreakBefore: true, keepNext: true, keepLines: true, spacing: { before: 0, after: 480 }, alignment: AlignmentType.LEFT, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: LETRA, size: 24, bold: true, color: "000000" },
        paragraph: { keepNext: true, keepLines: true, spacing: { before: 240, after: 120 }, indent: { left: 360 }, alignment: AlignmentType.LEFT, outlineLevel: 1 } },
      { id: "Leyenda", name: "Caption", basedOn: "Normal", run: { font: LETRA, size: 18, italics: true },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { line: 240, lineRule: LineRuleType.AUTO } } },
      { id: "Fuente", name: "Fuente", basedOn: "Normal", run: { font: LETRA, size: 16 },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { line: 240, lineRule: LineRuleType.AUTO } } },
      { id: "TituloIndice", name: "TOC Heading", basedOn: "Normal", run: { font: LETRA, size: 24, bold: true },
        paragraph: { alignment: AlignmentType.LEFT, spacing: { after: 480 } } },
    ],
  },
  numbering: { config: [
    { reference: "vinetas", levels: [{ level: 0, format: LevelFormat.BULLET, text: "\u2022", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
    { reference: "pasos18", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
  ] },
  sections: [
    { properties: { page: pagina }, children: portada },
    { properties: { page: { ...pagina, pageNumbers: { start: 1, formatType: NumberFormat.UPPER_ROMAN } } }, footers: pie(), children: frente },
    { properties: { page: { ...pagina, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } } }, footers: pie(), children: cuerpo },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  const destino = path.join(RAIZ, "docs", "INFORME_EVALUACION_3.docx");
  fs.writeFileSync(destino, buf);
  console.log("Informe:", destino);
});
