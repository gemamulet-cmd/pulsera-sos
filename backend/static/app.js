const boton = document.getElementById("boton-sos");
const estado = document.getElementById("estado");
const mensaje = document.getElementById("mensaje");
const volver = document.getElementById("volver");
const menu = document.getElementById("menu");

const DISPOSITIVO = document.body.dataset.dispositivo;
const CLAVE_EVENTO = "sos-pendiente-" + DISPOSITIVO;


async function verificarServidor() {
    boton.disabled = true;

    let pendiente;

    try {
        pendiente = localStorage.getItem(CLAVE_EVENTO);
    } catch (error) {
        estado.textContent = "ALMACENAMIENTO NO DISPONIBLE";
        estado.classList.add("pendiente");
        mensaje.textContent =
            "No se puede guardar una solicitud en este navegador.";
        return;
    }

    try {
        const respuesta = await fetch("/api/salud", {
            cache: "no-store"
        });

        if (!respuesta.ok) {
            throw new Error("Servidor no disponible");
        }

        if (pendiente) {
            estado.textContent = "SOLICITUD PENDIENTE";
            estado.classList.add("pendiente");
            mensaje.textContent =
                "Presioná SOS para reintentar la misma solicitud.";
        } else {
            estado.textContent = "SERVIDOR ACTIVO";
            estado.classList.remove("pendiente");
        }

        boton.disabled = false;

    } catch (error) {
        estado.textContent = "SIN CONEXIÓN";
        estado.classList.add("pendiente");

        mensaje.textContent = pendiente
            ? "La solicitud sigue guardada. Presioná SOS para reintentar."
            : "Podés presionar SOS para guardar la solicitud y reintentar después.";
        boton.disabled = false;
    }
}


boton.addEventListener("click", async () => {
    if (boton.disabled) return;

    boton.disabled = true;

    let evento;
    let guardado;

    try {
        guardado = localStorage.getItem(CLAVE_EVENTO);

        if (!guardado) {
            evento = {
                evento_id: crypto.randomUUID(),
                fecha_evento: new Date().toISOString()
            };
            guardado = JSON.stringify(evento);
            localStorage.setItem(CLAVE_EVENTO, guardado);
        } else if (/^[A-Za-z0-9_-]{1,100}$/.test(guardado)) {
            // Pendiente anterior a CON-02: no conocemos su activación.
            evento = { evento_id: guardado, fecha_evento: null };
        } else {
            evento = JSON.parse(guardado);
            if (
                !evento ||
                typeof evento.evento_id !== "string" ||
                !/^[A-Za-z0-9_-]{1,100}$/.test(evento.evento_id) ||
                !(evento.fecha_evento === null ||
                  typeof evento.fecha_evento === "string")
            ) {
                throw new Error("Solicitud pendiente inválida");
            }
        }

    } catch (error) {
        estado.textContent = "NO SE PUDO PREPARAR LA ALERTA";
        estado.classList.add("pendiente");

        mensaje.textContent =
            "No se pudo guardar la solicitud. No se envió.";

        boton.disabled = false;
        return;
    }

    boton.classList.add("procesando");
    estado.classList.add("pendiente");

    estado.textContent = "REGISTRANDO SOLICITUD";
    mensaje.textContent = "Procesando alerta...";
    menu.hidden = true;
    volver.hidden = true;

    const controlador = new AbortController();
    const tiempo = setTimeout(
        () => controlador.abort(), 10000
    );

    try {
        const respuesta = await sosFetch("/api/alertas", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                dispositivo: DISPOSITIVO,
                evento_id: evento.evento_id,
                fecha_evento: evento.fecha_evento
            }),
            signal: controlador.signal
        });

        if ([401, 403].includes(respuesta.status)) {
            estado.textContent = "SESIÓN REQUERIDA";
            mensaje.textContent = "La solicitud sigue guardada. Iniciá sesión nuevamente para reintentar.";
            volver.hidden = false;
            return;
        }

        if (![200, 201].includes(respuesta.status)) {
            throw new Error("Error al registrar");
        }

        const alerta = await esperarConCancelacion(respuesta.json(), controlador.signal);
        controlador.signal.throwIfAborted();

        if (
            !alerta ||
            alerta.evento_id !== evento.evento_id ||
            alerta.dispositivo !== DISPOSITIVO ||
            !Number.isInteger(alerta.id) ||
            alerta.id <= 0
        ) {
            throw new Error("Confirmación inválida");
        }

        if (localStorage.getItem(CLAVE_EVENTO) === guardado) {
            localStorage.removeItem(CLAVE_EVENTO);
        }

        estado.textContent = "SOLICITUD REGISTRADA";
        estado.classList.remove("pendiente");

        mensaje.textContent =
            "Alerta #" + alerta.id +
            " guardada. No se enviaron avisos reales.";

        volver.textContent = "VOLVER AL INICIO";
        volver.hidden = false;

    } catch (error) {
        estado.textContent = "REGISTRO NO CONFIRMADO";

        mensaje.textContent =
            "La solicitud sigue guardada. Presioná SOS para reintentar.";

        boton.disabled = false;
        volver.textContent = "VOLVER PARA REINTENTAR";
        volver.hidden = false;

    } finally {
        clearTimeout(tiempo);
        boton.classList.remove("procesando");
        menu.hidden = false;
    }
});


volver.addEventListener("click", () => {
    window.location.reload();
});


verificarServidor();
