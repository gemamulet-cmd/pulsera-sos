const dispositivo = "pulsera-demo-001";

const estado = document.getElementById("estado-panel");
const historial = document.getElementById("historial-alertas");

async function actualizarPanel() {

    try {
        const [respuestaAlertas, respuestaContactos] =
            await Promise.all([
                fetch("/api/alertas"),
                fetch("/api/contactos?dispositivo=" + dispositivo)
            ]);

        if (!respuestaAlertas.ok || !respuestaContactos.ok) {
            throw new Error("Error de conexión");
        }

        const registros = await respuestaAlertas.json();
        const contactos = await respuestaContactos.json();

        const alertas = registros.filter(
            alerta => alerta.dispositivo === dispositivo
        );

        document.getElementById("total-alertas").textContent =
            alertas.length;

        document.getElementById("total-contactos").textContent =
            contactos.length;

        estado.textContent = "SERVIDOR ACTIVO";
        estado.classList.remove("pendiente");

        historial.replaceChildren();

        if (alertas.length === 0) {
            historial.textContent = "No hay alertas registradas.";
        }

        alertas.forEach(alerta => {

            const tarjeta = document.createElement("article");
            tarjeta.className = "tarjeta alerta";

            const titulo = document.createElement("h3");
            titulo.textContent = "Alerta SOS #" + alerta.id;

            const fecha = document.createElement("p");
            fecha.textContent = new Date(alerta.fecha)
                .toLocaleString("es-AR", {
    hourCycle: "h23"
});

            const situacion = document.createElement("p");
            situacion.textContent = "Estado: " + alerta.estado;

            tarjeta.append(titulo, fecha, situacion);
            historial.appendChild(tarjeta);

        });

    } catch (error) {
        estado.textContent = "SIN CONEXIÓN - Datos no actualizados";
        estado.classList.add("pendiente");

    } finally {
        setTimeout(actualizarPanel, 5000);
    }
}

actualizarPanel();