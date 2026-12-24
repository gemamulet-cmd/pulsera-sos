// El token CSRF vive solo en memoria. Las credenciales nunca se persisten aquí.
let consultaSesion = null;
let temporizadorSesion;

function esperarConCancelacion(promesa, signal, alCancelar) {
    if (!signal) return promesa;
    return new Promise((resolve, reject) => {
        let terminada = false;
        const terminar = (callback, valor) => {
            if (terminada) return;
            terminada = true;
            signal.removeEventListener("abort", cancelar);
            callback(valor);
        };
        const cancelar = () => {
            if (terminada) return;
            alCancelar?.();
            terminar(reject, signal.reason);
        };
        signal.addEventListener("abort", cancelar, {once: true});
        // También consumir rechazos tardíos, sin modificar un intento posterior.
        Promise.resolve(promesa).then(
            valor => terminar(resolve, valor),
            error => terminar(reject, error)
        );
        if (signal.aborted) cancelar();
    });
}

function consultarSesion(signal) {
    signal?.throwIfAborted();
    if (!consultaSesion) {
        const consulta = {controlador: new AbortController(), pendiente: true};
        consultaSesion = consulta;
        consulta.promesa = (async () => {
            try {
                const respuesta = await fetch("/api/sesion", {
                    cache: "no-store", signal: consulta.controlador.signal
                });
                consulta.controlador.signal.throwIfAborted();
                if (!respuesta.ok) throw new Error("Sesión no disponible");
                const sesion = await respuesta.json();
                consulta.controlador.signal.throwIfAborted();
                if (consultaSesion === consulta) {
                    clearTimeout(temporizadorSesion);
                    if (!sesion.autenticada) sesionVencida();
                    else temporizadorSesion = setTimeout(sesionVencida, sesion.vence_en * 1000);
                }
                return sesion;
            } catch (error) {
                if (consultaSesion === consulta) consultaSesion = null;
                throw error;
            } finally {
                consulta.pendiente = false;
            }
        })();
    }
    const consulta = consultaSesion;
    return esperarConCancelacion(consulta.promesa, signal, () => {
        if (consulta.pendiente) {
            if (consultaSesion === consulta) consultaSesion = null;
            consulta.controlador.abort();
        }
    });
}

const sesionActual = consultarSesion();
// Evitar un rechazo sin manejar mientras la página está offline.
sesionActual.catch(() => {});

function sesionVencida() {
    if (document.getElementById("boton-sos")) {
        document.getElementById("estado-sesion").textContent =
            "Sesión vencida. Podés conservar un SOS pendiente e iniciar sesión para enviarlo.";
    } else {
        document.querySelector("main")?.replaceChildren();
        window.location.replace("/login?dispositivo=" + encodeURIComponent(document.body.dataset.dispositivo));
    }
}

async function sosFetch(url, opciones = {}) {
    const sesion = await consultarSesion(opciones.signal);
    opciones.signal?.throwIfAborted();
    const headers = new Headers(opciones.headers);
    if (opciones.method && !["GET", "HEAD"].includes(opciones.method)) {
        headers.set("X-CSRF-Token", sesion.csrf);
    }
    const respuesta = await esperarConCancelacion(
        fetch(url, {...opciones, headers}), opciones.signal
    );
    opciones.signal?.throwIfAborted();
    if ([401, 403].includes(respuesta.status) && !document.getElementById("boton-sos")) {
        sesionVencida();
    }
    return respuesta;
}

document.getElementById("cerrar-sesion")?.addEventListener("click", async () => {
    try {
        // Otra pestaña puede haber renovado la sesión y rotado el CSRF.
        const consulta = await fetch("/api/sesion", {cache: "no-store"});
        if (!consulta.ok) throw new Error("Sesión no disponible");
        const actual = await consulta.json();
        const respuesta = await fetch("/api/logout", {
            method: "POST", headers: {"X-CSRF-Token": actual.csrf}
        });
        if (respuesta.ok || respuesta.status === 401) window.location.replace("/login");
        else throw new Error("No confirmado");
    } catch {
        document.getElementById("estado-sesion").textContent =
            "Cierre no confirmado. Revisá la conexión e intentá nuevamente.";
    }
});

window.addEventListener("pageshow", evento => {
    if (evento.persisted) window.location.reload();
});
