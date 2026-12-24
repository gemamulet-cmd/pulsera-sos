const dispositivo = document.body.dataset.dispositivo;

const lista = document.getElementById("lista-contactos");
const formulario = document.getElementById("formulario-contacto");
const mensaje = document.getElementById("mensaje-contacto");
const estadoLista = document.getElementById("estado-lista");
const guardar = document.getElementById("guardar-contacto");


async function cargarContactos() {
    try {
        const respuesta = await sosFetch(
            "/api/contactos?dispositivo=" + dispositivo
        );

        if (!respuesta.ok) {
            throw new Error("Error al consultar");
        }

        const contactos = await respuesta.json();

        lista.replaceChildren();

        estadoLista.textContent =
            contactos.length + " contacto(s) registrado(s)";

        contactos.forEach(contacto => {
            const elemento = document.createElement("li");

            const nombre = document.createElement("strong");
            nombre.textContent = contacto.nombre;

            const telefono = document.createElement("p");
            telefono.textContent = contacto.telefono;

            elemento.append(nombre, telefono);
            lista.appendChild(elemento);
        });

    } catch (error) {
        estadoLista.textContent =
            "No se pudieron actualizar los contactos.";
    }
}


formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();

    guardar.disabled = true;

    const nombre = document.getElementById("nombre").value;
    const telefono = document.getElementById("telefono").value;

    try {
        const respuesta = await sosFetch("/api/contactos", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                dispositivo,
                nombre,
                telefono
            })
        });

        const datos = await respuesta.json();

        if (!respuesta.ok) {
            mensaje.textContent = datos.error ||
                "No se pudo registrar el contacto.";
            return;
        }

        mensaje.textContent = "Contacto guardado correctamente.";

        formulario.reset();
        await cargarContactos();

    } catch (error) {
        mensaje.textContent =
            "Registro no confirmado. Revisá la lista.";

    } finally {
        guardar.disabled = false;
    }
});


cargarContactos();

formulario.addEventListener("input", () => {
    mensaje.textContent = "";
});