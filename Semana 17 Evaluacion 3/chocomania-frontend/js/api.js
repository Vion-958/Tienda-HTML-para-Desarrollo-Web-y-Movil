// Capa de datos: todo pasa por el API Gateway; el token vive en una cookie HttpOnly.

(function (global) {
  const BASE = ((global.CHOCO_CONFIG || {}).gatewayUrl || "").replace(/\/$/, "");
  const TIMEOUT_MS = 8000;

  function normalizar(p) {
    return {
      ...p,
      id: String(p.id),
      tags: Array.isArray(p.tags) ? p.tags : [],
      imagenes: Array.isArray(p.imagenes) && p.imagenes.length ? p.imagenes : p.imagen ? [p.imagen] : [],
      categoria: p.categoria || "Otros",
    };
  }

  // Devuelve { status, data }; status 0 = sin respuesta.
  async function request(path, { method = "GET", body, form, headers = {}, timeout = TIMEOUT_MS } = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    try {
      const opciones = { method, credentials: "include", signal: controller.signal, headers: { ...headers } };
      if (form) {
        opciones.body = form; // multipart: el navegador pone el boundary
      } else if (body !== undefined) {
        opciones.headers["Content-Type"] = "application/json";
        opciones.body = JSON.stringify(body);
      }
      const res = await fetch(`${BASE}${path}`, opciones);
      let data = null;
      try {
        data = await res.json();
      } catch (e) {
        data = null;
      }
      return { status: res.status, data };
    } catch (err) {
      return { status: 0, data: null };
    } finally {
      clearTimeout(timer);
    }
  }

  // --- sesion

  let usuarioCache;

  async function login(username, password) {
    const r = await request("/auth/login", { method: "POST", body: { username, password } });
    if (r.status === 200) usuarioCache = r.data;
    return r;
  }

  async function registrar(username, password) {
    const r = await request("/auth/register", { method: "POST", body: { username, password } });
    if (r.status === 201) usuarioCache = r.data;
    return r;
  }

  async function me() {
    if (usuarioCache !== undefined) return usuarioCache;
    const r = await request("/auth/me");
    usuarioCache = r.status === 200 && r.data && r.data.username ? r.data : null;
    return usuarioCache;
  }

  async function logout() {
    const r = await request("/auth/logout", { method: "POST" });
    usuarioCache = null;
    return r;
  }

  // --- catalogo (inventory)

  let cache = null;
  let origenDatos = null;

  async function fetchProductos() {
    if (cache) return cache;
    const r = await request("/api/products?tamano=50");
    if (r.status === 200 && r.data && Array.isArray(r.data.products)) {
      origenDatos = "gateway";
      cache = r.data.products.map(normalizar);
      return cache;
    }
    // Sin respuesta de inventory no se muestran productos: precios y stock serian inventados.
    origenDatos = "sin_conexion";
    return [];
  }

  // null = no existe; { sinConexion: true } = inventory no respondio.
  async function fetchProducto(id) {
    if (!id) return null;
    const r = await request(`/api/products/${encodeURIComponent(id)}`);
    if (r.status === 200 && r.data && r.data.product) return normalizar(r.data.product);
    if (r.status === 404) return null;
    return { sinConexion: true };
  }

  function invalidar(r, ...ok) {
    if (ok.includes(r.status)) cache = null;
    return r;
  }

  const crearProducto = async (form) =>
    invalidar(await request("/api/products", { method: "POST", form, timeout: 30000 }), 201);
  const editarProducto = async (id, form) =>
    invalidar(await request(`/api/products/${encodeURIComponent(id)}`, { method: "PUT", form, timeout: 30000 }), 200);
  const eliminarProducto = async (id) =>
    invalidar(await request(`/api/products/${encodeURIComponent(id)}`, { method: "DELETE" }), 200);

  // --- clientes, pedidos y pagos

  const miPerfil = () => request("/api/clients/me");
  const guardarPerfil = (perfil) => request("/api/clients/me", { method: "PUT", body: perfil });

  // La misma clave en un reintento devuelve el pedido ya creado en vez de crear otro.
  const crearPedido = async (pedido, clave) =>
    invalidar(await request("/api/orders", { method: "POST", body: pedido, headers: clave ? { "Idempotency-Key": clave } : {} }), 201);
  const fetchPedidos = () => request("/api/orders");
  const cancelarPedido = async (id) =>
    invalidar(await request(`/api/orders/${encodeURIComponent(id)}/cancel`, { method: "POST" }), 200);
  const cambiarEstado = (id, estado, motivo = "") =>
    request(`/api/admin/orders/${encodeURIComponent(id)}/estado`, { method: "PATCH", body: { estado, motivo } });

  const iniciarPago = (pedidoId) => request("/api/payments", { method: "POST", body: { pedido_id: Number(pedidoId) } });
  const confirmarTransferencia = (pagoId) =>
    request(`/api/admin/payments/${encodeURIComponent(pagoId)}/confirmar`, { method: "POST" });

  // Cotizaciones y contacto (clients).
  const enviarSolicitud = (datos) => request("/api/solicitudes", { method: "POST", body: datos });
  const adminSolicitudes = (estado) => request(`/api/admin/solicitudes${estado ? `?estado=${estado}` : ""}`);
  const marcarSolicitud = (id, estado) =>
    request(`/api/admin/solicitudes/${encodeURIComponent(id)}`, { method: "PATCH", body: { estado } });

  // Consulta GraphQL agregada.
  async function graphql(query, variables = {}) {
    const r = await request("/api/graphql", { method: "POST", body: { query, variables } });
    return { status: r.status, data: r.data && r.data.data, errors: (r.data && r.data.errors) || [] };
  }

  // Lleva al proveedor de pago: Webpay pide un POST con token_ws; el sandbox, un enlace.
  function irAPagar(pago) {
    if (pago.redirect_metodo === "POST") {
      const form = document.createElement("form");
      form.method = "POST";
      form.action = pago.redirect_url;
      Object.entries(pago.redirect_campos || {}).forEach(([nombre, valor]) => {
        const campo = document.createElement("input");
        campo.type = "hidden";
        campo.name = nombre;
        campo.value = valor;
        form.appendChild(campo);
      });
      document.body.appendChild(form);
      form.submit();
      return;
    }
    global.location.href = pago.redirect_url;
  }

  function formatCLP(numero) {
    return "$" + Math.round(Number(numero) || 0).toLocaleString("es-CL");
  }

  global.ChocoAPI = {
    login,
    registrar,
    me,
    logout,
    fetchProductos,
    fetchProducto,
    crearProducto,
    editarProducto,
    eliminarProducto,
    miPerfil,
    guardarPerfil,
    crearPedido,
    fetchPedidos,
    cancelarPedido,
    cambiarEstado,
    iniciarPago,
    confirmarTransferencia,
    graphql,
    enviarSolicitud,
    adminSolicitudes,
    marcarSolicitud,
    formatCLP,
    irAPagar,
    get origenDatos() {
      return origenDatos;
    },
  };
})(window);
