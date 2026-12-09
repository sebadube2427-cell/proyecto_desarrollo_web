
// ==========================================
// CONFIGURACIÓN
// ==========================================

const API_URL_ADMIN = "http://127.0.0.1:8000/api";

const CLAVES_ADMIN = {
    pedidos: "admin_pedidos",
    solicitudes: "admin_solicitudes",
    ganancias: "admin_ganancias",
    usuario: "admin_user_id"
};

const RUTAS_ADMIN = {
    login: "../html/login.html",
    perfil: "../html/perfil.html"
};


// ==========================================
// FUNCIONES AUXILIARES
// ==========================================

// Evitar que los datos provenientes de MongoDB
// puedan insertar código HTML o JavaScript.
function escaparHTML(valor) {
    return String(valor ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


// Procesar respuestas del backend, incluso si no son JSON.
async function obtenerRespuesta(respuesta) {
    const texto = await respuesta.text();

    if (!texto) return {};

    try {
        return JSON.parse(texto);
    } catch {
        return { detail: texto };
    }
}


// Gestionar sesiones expiradas o sin autorización.
function manejarSesionNoAutorizada() {

    Object.values(CLAVES_ADMIN).forEach(clave => {
        sessionStorage.removeItem(clave);
    });

    window.location.replace(RUTAS_ADMIN.login);
}


// ==========================================
// CONSULTAS AL BACKEND
// ==========================================

async function consultarAdmin(endpoint, clave) {

    const respuesta = await fetch(`${API_URL_ADMIN}${endpoint}`, {
        method: "GET",
        credentials: "include"
    });

    if (respuesta.status === 401 || respuesta.status === 403) {
        manejarSesionNoAutorizada();
        throw new Error("La sesión ha expirado o no tienes autorización.");
    }

    const datos = await obtenerRespuesta(respuesta);

    if (!respuesta.ok) {
        throw new Error(
            datos.detail || `Error al consultar ${endpoint}: ${respuesta.status}`
        );
    }

    sessionStorage.setItem(clave, JSON.stringify(datos));

    return datos;
}


// Obtener pedidos.
async function cargarPedidosAdmin() {

    return consultarAdmin(
        "/admin/orders",
        CLAVES_ADMIN.pedidos
    );
}


// Obtener solicitudes.
async function cargarSolicitudesAdmin() {

    return consultarAdmin(
        "/admin/solicitudes",
        CLAVES_ADMIN.solicitudes
    );
}


// Obtener ganancias.
async function cargarGananciasAdmin() {

    return consultarAdmin(
        "/admin/ganancias",
        CLAVES_ADMIN.ganancias
    );
}


// ==========================================
// CARGA DE DATOS ADMINISTRATIVOS
// ==========================================

async function cargarDatosAdmin() {

    // Consultar siempre el backend al entrar al panel.
    // Así evitamos utilizar información desactualizada.
    await Promise.all([
        cargarPedidosAdmin(),
        cargarSolicitudesAdmin(),
        cargarGananciasAdmin()
    ]);

    console.log("Datos administrativos actualizados correctamente.");
}


// ==========================================
// VERIFICACIÓN DE SESIÓN Y ROL
// ==========================================

async function verificarSesionAdmin() {

    try {

        const respuesta = await fetch(`${API_URL_ADMIN}/introspect`, {
            method: "POST",
            credentials: "include"
        });

        const sesion = await obtenerRespuesta(respuesta);

        if (
            !respuesta.ok ||
            !sesion.active ||
            sesion.rol !== "admin"
        ) {
            console.error(
                "Sesión no válida o el usuario no tiene rol admin.",
                sesion
            );

            return false;
        }

        return true;

    } catch (error) {

        console.error("Error verificando sesión:", error);

        return false;
    }
}


// ==========================================
// NAVBAR ADMINISTRATIVO
// ==========================================

function mostrarNavbarAdmin() {

    const contenedor = document.getElementById("admin_navbar");

    if (!contenedor) return;

    const paginaActual = window.location.pathname.split("/").pop();

    contenedor.innerHTML = `
        <nav class="navbar navbar-expand-lg navbar-dark navbar-admin">

            <div class="container-fluid">

                <a class="navbar-brand" href="index.html">
                    Panel administrativo
                </a>

                <button
                    class="navbar-toggler"
                    type="button"
                    data-bs-toggle="collapse"
                    data-bs-target="#navbarAdmin"
                    aria-controls="navbarAdmin"
                    aria-expanded="false"
                    aria-label="Mostrar navegación"
                >
                    <span class="navbar-toggler-icon"></span>
                </button>

                <div class="collapse navbar-collapse" id="navbarAdmin">

                    <ul class="navbar-nav me-auto mb-2 mb-lg-0">

                        <li class="nav-item">
                            <a
                                class="nav-link ${paginaActual === "index.html" ? "active" : ""}"
                                href="index.html"
                            >
                                Dashboard
                            </a>
                        </li>

                        <li class="nav-item">
                            <a
                                class="nav-link ${paginaActual === "productos.html" ? "active" : ""}"
                                href="productos.html"
                            >
                                Productos
                            </a>
                        </li>

                        <li class="nav-item">
                            <a
                                class="nav-link"
                                href="../html/index.html"
                            >
                                Tienda principal
                            </a>
                        </li>

                    </ul>

                </div>

            </div>

        </nav>
    `;
}


// ==========================================
// RESUMEN DEL DASHBOARD
// ==========================================

function mostrarResumenDashboard() {

    const contenedor = document.getElementById("resumenDashboard");

    // Si estamos en otra página administrativa, no hacemos nada.
    if (!contenedor) return;

    const pedidos = JSON.parse(
        sessionStorage.getItem(CLAVES_ADMIN.pedidos) || "[]"
    );

    const solicitudes = JSON.parse(
        sessionStorage.getItem(CLAVES_ADMIN.solicitudes) || "[]"
    );

    const datosGanancias = JSON.parse(
        sessionStorage.getItem(CLAVES_ADMIN.ganancias) || "{}"
    );

    // Calcular cantidad de pedidos según su estado.
    const pedidosPreparacion = pedidos.filter(
        pedido => pedido.estado === "preparacion"
    ).length;

    const pedidosPendientes = pedidos.filter(
        pedido => pedido.estado === "pendiente"
    ).length;

    const solicitudesPendientes = Array.isArray(solicitudes)
        ? solicitudes.length
        : 0;

    const ganancias = Number(datosGanancias.ganancias) || 0;

    contenedor.innerHTML = `
        <div class="dashboard-grid">

            <div class="card dashboard-card">
                <div class="card-body">
                    <h6 class="dashboard-card-title">
                        Ganancias del mes
                    </h6>

                    <h3 class="dashboard-value">
                        ${formatearMoneda(ganancias)}
                    </h3>

                    <p class="text-muted mb-0">
                        Últimos 30 días
                    </p>
                </div>
            </div>

            <div class="card dashboard-card">
                <div class="card-body">
                    <h6 class="dashboard-card-title">
                        Pedidos en preparación
                    </h6>

                    <h3 class="dashboard-value">
                        ${pedidosPreparacion}
                    </h3>
                </div>
            </div>

            <div class="card dashboard-card">
                <div class="card-body">
                    <h6 class="dashboard-card-title">
                        Pedidos pendientes
                    </h6>

                    <h3 class="dashboard-value">
                        ${pedidosPendientes}
                    </h3>
                </div>
            </div>

            <div class="card dashboard-card">
                <div class="card-body">
                    <h6 class="dashboard-card-title">
                        Solicitudes pendientes
                    </h6>

                    <h3 class="dashboard-value">
                        ${solicitudesPendientes}
                    </h3>
                </div>
            </div>

        </div>
    `;
}


// ==========================================
// PEDIDOS PENDIENTES DE PAGO
// ==========================================

function mostrarPedidosPendientesPago() {

    const contenedor = document.getElementById("pedidos_pendientes_pago");

    if (!contenedor) return;

    const pedidos = JSON.parse(
        sessionStorage.getItem(CLAVES_ADMIN.pedidos) || "[]"
    );

    // Filtrar pedidos pendientes.
    const pedidosPendientes = pedidos.filter(
        pedido => pedido.estado === "pendiente"
    );

    contenedor.innerHTML = "";

    // Si no existen pedidos pendientes.
    if (pedidosPendientes.length === 0) {

        contenedor.innerHTML = `
            <div class="col-12">
                <div class="alert alert-success">
                    No hay pedidos pendientes de pago.
                </div>
            </div>
        `;

        return;
    }

    // Crear una tarjeta por cada pedido.
    pedidosPendientes.forEach(pedido => {

        const id = String(pedido._id || "");

        const productos = Array.isArray(pedido.productos)
            ? pedido.productos
            : [];

        const productosHTML = productos.map(producto => `
            <li class="list-group-item d-flex justify-content-between">

                <span>
                    ${escaparHTML(producto.nombre)}
                    x${escaparHTML(producto.cantidad)}
                </span>

                <span>
                    ${formatearMoneda(
                        Number(producto.precio) *
                        Number(producto.cantidad)
                    )}
                </span>

            </li>
        `).join("");

        const fecha = pedido.fecha
            ? new Date(pedido.fecha).toLocaleString("es-CL")
            : "Sin fecha";

        const tarjeta = document.createElement("div");

        tarjeta.className = "col-12 col-lg-6";

        tarjeta.innerHTML = `
            <div class="card h-100 shadow-sm">

                <div class="card-header d-flex justify-content-between align-items-center">

                    <strong>
                        Pedido #${escaparHTML(id.slice(-6) || "Sin ID")}
                    </strong>

                    <span class="badge bg-warning text-dark">
                        Pendiente de pago
                    </span>

                </div>

                <div class="card-body">

                    <p class="mb-2">
                        <strong>Fecha:</strong>
                        ${escaparHTML(fecha)}
                    </p>

                    <p class="mb-2">
                        <strong>Dirección:</strong>
                        ${escaparHTML(
                            pedido.direccion || "No especificada"
                        )}
                    </p>

                    <p class="mb-2">
                        <strong>Observación:</strong>
                        ${escaparHTML(
                            pedido.observacion || "Sin observaciones"
                        )}
                    </p>

                    <hr>

                    <h6>Productos</h6>

                    <ul class="list-group mb-3">
                        ${productosHTML}
                    </ul>

                    <div class="d-flex justify-content-between align-items-center mb-3">

                        <strong>Total del pedido:</strong>

                        <strong class="fs-5">
                            ${formatearMoneda(pedido.total)}
                        </strong>

                    </div>

                    <div class="d-grid gap-2">

                        <button
                            type="button"
                            class="btn btn-success"
                            data-accion="pagado"
                            data-id="${escaparHTML(id)}"
                        >
                            <i class="bi bi-check-circle me-2"></i>
                            Marcar como pagado
                        </button>

                        <button
                            type="button"
                            class="btn btn-outline-danger"
                            data-accion="devuelto"
                            data-id="${escaparHTML(id)}"
                        >
                            <i class="bi bi-arrow-return-left me-2"></i>
                            Marcar como devuelto
                        </button>

                    </div>

                </div>

            </div>
        `;

        // Asociar eventos a los botones.
        tarjeta.querySelectorAll("button[data-accion]").forEach(boton => {

            boton.addEventListener("click", () => {

                actualizarEstadoPedido(
                    boton.dataset.id,
                    boton.dataset.accion,
                    boton
                );

            });

        });

        contenedor.appendChild(tarjeta);

    });
}


// ==========================================
// ACTUALIZAR ESTADO DE UN PEDIDO
// ==========================================

async function actualizarEstadoPedido(pedidoId, nuevoEstado, boton) {

    const estadosPermitidos = ["pagado", "devuelto"];

    if (!estadosPermitidos.includes(nuevoEstado)) {

        alert("El estado solicitado no es válido.");

        return;
    }

    const esPago = nuevoEstado === "pagado";

    const accion = esPago
        ? "marcar como pagado"
        : "marcar como devuelto";

    const confirmar = confirm(
        `¿Estás seguro de que deseas ${accion} este pedido?`
    );

    if (!confirmar) return;

    const textoOriginal = boton.innerHTML;

    try {

        boton.disabled = true;

        boton.innerHTML = `
            <span
                class="spinner-border spinner-border-sm me-2"
                role="status"
            ></span>

            Actualizando...
        `;

        // Actualizar pedido mediante el gateway.
        const respuesta = await fetch(
            `${API_URL_ADMIN}/admin/orders/${encodeURIComponent(pedidoId)}`,
            {
                method: "PATCH",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    estado: nuevoEstado
                })
            }
        );

        if (respuesta.status === 401 || respuesta.status === 403) {

            manejarSesionNoAutorizada();

            return;
        }

        const resultado = await obtenerRespuesta(respuesta);

        if (!respuesta.ok) {

            throw new Error(
                resultado.detail ||
                `No se pudo actualizar el pedido (${respuesta.status}).`
            );

        }

        // Volver a consultar los pedidos y ganancias
        // para mantener sessionStorage sincronizado con MongoDB.
        await Promise.all([
            cargarPedidosAdmin(),
            cargarGananciasAdmin()
        ]);

        // Actualizar las secciones del panel.
        mostrarPedidosPendientesPago();
        mostrarResumenDashboard();

        alert(
            esPago
                ? "El pedido se marcó como pagado correctamente."
                : "El pedido se marcó como devuelto correctamente."
        );

    } catch (error) {

        console.error("Error al actualizar el pedido:", error);

        alert(
            error.message ||
            "Ocurrió un error al actualizar el pedido."
        );

        boton.disabled = false;
        boton.innerHTML = textoOriginal;

    }
}


// ==========================================
// FUNCIONES PARA LOS BOTONES
// ==========================================

// Marcar pedido como pagado.
async function confirmarPagoPedido(pedidoId, boton) {

    return actualizarEstadoPedido(
        pedidoId,
        "pagado",
        boton
    );
}


// Marcar pedido como devuelto.
async function devolverPedido(pedidoId, boton) {

    return actualizarEstadoPedido(
        pedidoId,
        "devuelto",
        boton
    );
}


// ==========================================
// FORMATEAR MONEDA
// ==========================================

function formatearMoneda(valor) {

    return new Intl.NumberFormat("es-CL", {
        style: "currency",
        currency: "CLP",
        maximumFractionDigits: 0
    }).format(Number(valor) || 0);
}


// ==========================================
// INICIALIZACIÓN
// ==========================================

document.addEventListener("DOMContentLoaded", async () => {

    try {

        const sesionValida = await verificarSesionAdmin();

        if (!sesionValida) {

            window.location.replace(RUTAS_ADMIN.login);

            return;
        }

        mostrarNavbarAdmin();

        await cargarDatosAdmin();

        mostrarResumenDashboard();

        mostrarPedidosPendientesPago();

    } catch (error) {

        console.error(
            "Error al inicializar el panel:",
            error
        );

        alert(
            "No fue posible cargar toda la información del panel administrativo."
        );

    }

});
