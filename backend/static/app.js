const boton = document.getElementById("boton-sos");
const estado = document.getElementById("estado");
const mensaje = document.getElementById("mensaje");
const volver = document.getElementById("volver");
const menu = document.getElementById("menu");


async function verificarServidor() {
    boton.disabled = true;

    try {
        const respuesta = await fetch("/api/salud");

        if (!respuesta.ok) {
            throw new Error("Servidor no disponible");
        }

        estado.textContent = "SERVIDOR ACTIVO";
        estado.classList.remove("pendiente");
        boton.disabled = false;

    } catch (error) {
        estado.textContent = "SIN CONEXIÓN";
        estado.classList.add("pendiente");
        mensaje.textContent =
            "Servidor no disponible. Actualizá la página.";
    }
}


boton.addEventListener("click", async () => {

    boton.disabled = true;
    boton.classList.add("procesando");
    estado.classList.add("pendiente");

    estado.textContent = "REGISTRANDO SOLICITUD";
    mensaje.textContent = "Procesando alerta...";
    menu.hidden = true;

    try {
        const respuesta = await fetch("/api/alertas", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                dispositivo: "pulsera-demo-001"
            })
        });

        if (!respuesta.ok) {
            throw new Error("Error al registrar");
        }

        const alerta = await respuesta.json();

        estado.textContent = "SOLICITUD REGISTRADA";

        mensaje.textContent =
            "Alerta #" + alerta.id +
            " guardada. No se enviaron avisos reales.";

        volver.hidden = false;

    } catch (error) {
        estado.textContent = "REGISTRO NO CONFIRMADO";

        mensaje.textContent =
            "Revisá los registros antes de repetir la solicitud.";

        volver.hidden = false;
    }

});


volver.addEventListener("click", () => {
    window.location.reload();
});


verificarServidor();