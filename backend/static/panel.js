const dispositivo = document.body.dataset.dispositivo;

const estado = document.getElementById("estado-panel");
const historial = document.getElementById("historial-alertas");
const familiar = document.getElementById("familiar");
const mensaje = document.getElementById("mensaje-atencion");

let enviando = false;
let actualizando = false;

function formatoFecha(fecha) {
    if (!fecha || Number.isNaN(new Date(fecha).getTime())) {
        return "No disponible";
    }
    return new Date(fecha).toLocaleString("es-AR", {
        hourCycle: "h23"
    });
}

async function atenderAlerta(idAlerta) {

    const idContacto = Number(familiar.value);

    if (!idContacto) {
        mensaje.textContent = "Seleccioná un familiar.";
        return;
    }

    if (enviando) return;

    enviando = true;
    mensaje.textContent = "Registrando atención...";

    try {
        const respuesta = await sosFetch(
            `/api/alertas/${idAlerta}/atender`,
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    contacto_id: idContacto
                })
            }
        );

        const datos = await respuesta.json();

        if (!respuesta.ok) {
            mensaje.textContent = datos.error;
        } else {
            mensaje.textContent =
                "Atención confirmada por " +
                datos.responsable_nombre;
        }

    } catch (error) {
        mensaje.textContent =
            "No se pudo confirmar la atención. Verificá la conexión.";

    } finally {
        enviando = false;
        actualizarPanel();
    }
}

async function cambiarEstado(idAlerta, nuevoEstado) {

    const idContacto = Number(familiar.value);

    if (!idContacto) {
        mensaje.textContent = "Seleccioná un familiar.";
        return;
    }

    if (enviando) return;

    if (nuevoEstado === "resuelta") {
        const confirmar = window.confirm(
            "¿Confirmás que la persona recibió ayuda?"
        );

        if (!confirmar) return;
    }

    enviando = true;

    try {
        const respuesta = await sosFetch(
            `/api/alertas/${idAlerta}/estado`,
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    contacto_id: idContacto,
                    estado: nuevoEstado
                })
            }
        );

        const datos = await respuesta.json();

        mensaje.textContent = respuesta.ok
            ? "Estado actualizado correctamente."
            : datos.error;

    } catch (error) {
        mensaje.textContent =
            "No se pudo actualizar el estado.";

    } finally {
        enviando = false;
        actualizarPanel();
    }
}

async function actualizarPanel() {

    if (actualizando || enviando) return;

    actualizando = true;

    try {
        const [respuestaAlertas, respuestaContactos] =
            await Promise.all([
                sosFetch("/api/alertas"),
                sosFetch("/api/contactos?dispositivo=" + dispositivo)
            ]);

        if (!respuestaAlertas.ok || !respuestaContactos.ok) {
            throw new Error("Error de conexión");
        }

        const registros = await respuestaAlertas.json();
        const contactos = await respuestaContactos.json();

        if (enviando) return;

        const prioridad = {
    registrada: 0,
    en_atencion: 1,
    en_camino: 2,
    resuelta: 3
};

const alertas = registros
    .filter(alerta => alerta.dispositivo === dispositivo)
    .sort((a, b) =>
        (prioridad[a.estado] ?? 4) -
        (prioridad[b.estado] ?? 4) ||
        b.id - a.id
    );

        document.getElementById("total-alertas").textContent =
            alertas.length;

        document.getElementById("total-contactos").textContent =
            contactos.length;

        estado.textContent = "SERVIDOR ACTIVO";
        estado.classList.remove("pendiente");

        const seleccionado = familiar.value;

        familiar.replaceChildren(
            new Option("Seleccioná un contacto", "")
        );

        contactos.filter(contacto => contacto.id === Number(document.body.dataset.contacto)).forEach(contacto => {
            familiar.add(
                new Option(contacto.nombre, contacto.id)
            );
        });

        familiar.value = seleccionado;

        historial.replaceChildren();

        if (alertas.length === 0) {
            historial.textContent = "No hay alertas registradas.";
        }

        alertas.forEach(alerta => {

            const tarjeta = document.createElement("article");
tarjeta.className = "tarjeta alerta alerta-" + alerta.estado;
            const titulo = document.createElement("h3");
            titulo.textContent = "Alerta SOS #" + alerta.id;

            const fecha = document.createElement("p");
            fecha.className = "fecha-recepcion";
            fecha.textContent = "Recepción por el servidor: " + formatoFecha(alerta.fecha);

            const activacion = document.createElement("p");
            activacion.className = "fecha-evento";
            activacion.textContent = "Activación según el dispositivo: " +
                formatoFecha(alerta.fecha_evento);

            const situacion = document.createElement("p");
situacion.className = "estado-alerta";

            const estados = {
                registrada: "Esperando atención",
                en_atencion: "En atención",
                en_camino: "En camino",
                resuelta: "Resuelta"
            };

            situacion.textContent =
                "Estado: " + (estados[alerta.estado] || alerta.estado);

            const responsable = document.createElement("p");
            responsable.textContent =
                "Responsable: " +
                (alerta.responsable_nombre || "Sin asignar");

            const ubicacion = document.createElement("p");

const tieneUbicacion =
    Number.isFinite(alerta.latitud) &&
    Number.isFinite(alerta.longitud);

if (tieneUbicacion) {
    ubicacion.textContent =
        "Ubicación simulada: " +
        alerta.latitud + ", " + alerta.longitud;
} else {
    ubicacion.textContent = "Ubicación: no disponible";
}

tarjeta.append(
    titulo, activacion, fecha, situacion, responsable, ubicacion
);

if (tieneUbicacion) {

    const fechaUbicacion = document.createElement("p");

    fechaUbicacion.textContent =
        "Ubicación registrada: " +
        formatoFecha(alerta.fecha_ubicacion);

    const precision = document.createElement("p");

    precision.textContent =
        "Precisión simulada: " +
        (alerta.precision_m === null
            ? "No disponible"
            : alerta.precision_m + " metros");

    const mapa = document.createElement("a");

    mapa.href =
        "https://www.google.com/maps/search/?api=1&query=" +
        encodeURIComponent(
            alerta.latitud + "," + alerta.longitud
        );

    mapa.target = "_blank";
    mapa.rel = "noopener noreferrer";
    mapa.className = "boton-secundario";
    mapa.textContent = "VER UBICACIÓN EN EL MAPA (DEMO)";

    tarjeta.append(fechaUbicacion, precision, mapa);
}

            if (alerta.fecha_atencion) {
                const atencion = document.createElement("p");
                atencion.textContent =
                    "Atendida desde: " +
                    formatoFecha(alerta.fecha_atencion);

                tarjeta.appendChild(atencion);
            }

            if (alerta.estado === "registrada") {

                const boton = document.createElement("button");

                boton.textContent = "ME HAGO CARGO";
                boton.className = "boton-secundario";

                boton.addEventListener("click", () => {
                    atenderAlerta(alerta.id);
                });

                tarjeta.appendChild(boton);
            }
if (alerta.fecha_en_camino) {
    const salida = document.createElement("p");
    salida.textContent =
        "En camino desde: " +
        formatoFecha(alerta.fecha_en_camino);

    tarjeta.appendChild(salida);
}

if (alerta.fecha_resolucion) {
    const resuelta = document.createElement("p");
    resuelta.textContent =
        "Resuelta: " +
        formatoFecha(alerta.fecha_resolucion);

    tarjeta.appendChild(resuelta);
}

if (Number(familiar.value) === alerta.responsable_id) {

    if (alerta.estado === "en_atencion") {
        const boton = document.createElement("button");

        boton.textContent = "ESTOY EN CAMINO";
        boton.className = "boton-secundario";

        boton.addEventListener("click", () => {
            cambiarEstado(alerta.id, "en_camino");
        });

        tarjeta.appendChild(boton);
    }

    if (
        alerta.estado === "en_atencion" ||
        alerta.estado === "en_camino"
    ) {
        const boton = document.createElement("button");

        boton.textContent = "EMERGENCIA RESUELTA";
        boton.className = "boton-secundario";

        boton.addEventListener("click", () => {
            cambiarEstado(alerta.id, "resuelta");
        });

        tarjeta.appendChild(boton);
    }
}
            historial.appendChild(tarjeta);
        });

    } catch (error) {
        estado.textContent =
            "SIN CONEXIÓN - Datos no actualizados";

        estado.classList.add("pendiente");

        historial.querySelectorAll("button").forEach(boton => {
            boton.disabled = true;
        });

    } finally {
        actualizando = false;
    }
}
familiar.addEventListener("change", actualizarPanel);
actualizarPanel();
setInterval(actualizarPanel, 5000);
