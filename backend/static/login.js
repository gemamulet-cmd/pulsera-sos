document.getElementById("formulario-login").addEventListener("submit", async evento => {
    evento.preventDefault();
    const boton = evento.target.querySelector("button");
    boton.disabled = true;
    const mensaje = document.getElementById("mensaje-login");
    try {
        const inicio = await fetch("/api/sesion", {cache: "no-store"});
        if (!inicio.ok) throw new Error("Sesión no disponible");
        const sesion = await inicio.json();
        const respuesta = await fetch("/api/login", {
            method: "POST",
            headers: {"Content-Type": "application/json", "X-CSRF-Token": sesion.csrf},
            body: JSON.stringify({
                usuario: document.getElementById("usuario").value,
                password: document.getElementById("password").value
            })
        });
        document.getElementById("password").value = "";
        if (respuesta.ok) {
            const dispositivo = new URLSearchParams(window.location.search).get("dispositivo");
            window.location.replace(dispositivo ? "/?dispositivo=" + encodeURIComponent(dispositivo) : "/");
        }
        else mensaje.textContent = (await respuesta.json()).error;
    } catch {
        mensaje.textContent = "No se pudo iniciar sesión. Verificá la conexión.";
    } finally {
        document.getElementById("password").value = "";
        boton.disabled = false;
    }
});
