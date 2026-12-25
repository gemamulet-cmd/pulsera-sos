# Verificación SEC-01

Fecha: 24/12/2026. Base `3bec265`, rama `seguridad/sec-01`.
Credenciales ficticias y bases temporales exclusivamente. Ningún control se
desactiva por `TESTING`: las regresiones realizan login y usan CSRF real.

## Casos automatizados

| Grupo | Cobertura |
|---|---|
| 27 regresiones existentes | Contrato 201/200, idempotencia, ubicaciones, tipos y validaciones, contactos, seguimiento, fechas, migraciones temporales, cola, offline y confirmación perdida |
| Matriz de acceso | Anónimos rechazados en todos los endpoints privados; rutas públicas disponibles |
| Login | Usuario/contraseña incorrectos, respuesta genérica, límite de intentos, login correcto, cookie HttpOnly/SameSite, rotación de sesión y CSRF |
| CSRF | Login, logout, creación de alertas/contactos y ambos PATCH: token ausente, incorrecto, Unicode, de otra sesión, Origin ajeno y cross-site |
| Sesiones | Logout revoca incluso cookie copiada; cookie alterada rechazada; vencimiento absoluto pese a actividad; cierre sin sesión no autorizado |
| Familias | Dos familias aisladas en SQL e interfaces; datos, contactos y ubicación ajenos no visibles; suplantación de contacto y seguimiento ajeno rechazados |
| Dispositivos | Token incorrecto/ausente, ID desconocido, ID de otro dispositivo, suplantación en JSON, credenciales en cuerpo/URL, sesión web sin fallback ante token inválido |
| Permisos mínimos | Dispositivos no consultan historial, sesión, familiares ni gestionan contactos/seguimiento; repetición no revela responsable; segundo dispositivo tiene credencial propia |
| Cuenta sin vínculo | Contacto null permite SOS/contactos, pero crear contacto no concede permiso automático de seguimiento |
| Configuración | Secretos ausentes/cortos, entorno inválido, JSON inválido, mapas vacíos, credencial sin hash y TTL inválido fallan cerrados |
| Transporte | Cookies Secure y HSTS en HTTPS; HTTP de producción rechazado; encabezado de proxy no confiable no habilita HTTPS |
| Recursos | Cuerpo mayor a 16 KiB rechazado |
| Simulador | 401/403 conserva cola y detiene ejecución; recuperación tras confirmación perdida sin duplicados; token ausente/HTTP remoto no envían; desconexión limitada a tres intentos; no reenvía credenciales al recibir una redirección |
| Navegador | Login inválido/válido, contactos renderizados como texto, SOS, atención/en camino/resolución, logout; sin secretos en DOM/localStorage ni acceso JS a cookie |
| Recuperación web | Confirmación perdida + expiración (401) o CSRF obsoleto (403): conserva mismo evento/fecha y reenvía con 200 tras reingreso, sin duplicar |
| Panel caducado | Oculta información y redirige a login ante sesión revocada |
| Cierre y varias pestañas | Logout conserva pendientes; reingreso conserva dispositivo seleccionado; logout funciona tras rotación de CSRF por reautenticación en otra pestaña |

## Comandos

Desde la raíz, con Chrome instalado para Playwright:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\pyright.exe
git diff --check
Get-FileHash backend/pulsera_sos.db, backend/pulsera_sos_backup.db, simulador/pendientes.db
```

`pyrightconfig.json` selecciona explícitamente `.venv`. Los helpers de pruebas
cargan una configuración ficticia, autentican por `/api/login` y restauran
configuración y entorno al finalizar cada caso. Playwright usa Chrome headless y
servidores en puertos efímeros de loopback; nunca utiliza un servidor real abierto.

## Resultados

Ejecución inicial de SEC-01, anterior a la corrección del timeout, 24/12/2026:

- Suite completa: **49 pruebas aprobadas en 66.001 segundos**, código de salida 0.
  Incluye las 27 regresiones originales, 16 casos nuevos de API/simulador y 6 de
  navegador, además de sus subcasos positivos y negativos.
- Pyright: **0 errores, 0 advertencias, 0 informaciones**, código de salida 0.
- `git diff --check`: sin errores.
- SHA-256 de las tres bases reales: idénticos antes y después de la suite final.
- Rama final `seguridad/sec-01`, HEAD `3bec265`: sin commit, push ni merge.

Registro completo de la corrida en el equipo de trabajo:
`%TEMP%\abrazo-sec01-tests.txt`. Se capturó stdout/stderr y se conservó el código
de salida de Python explícitamente en PowerShell. No aparecen fallos ni
`ResourceWarning` en esa ejecución.

Las 27 regresiones adaptadas aprobaron en una ejecución inicial (40.787 s).
La primera ejecución de las pruebas web nuevas detectó dos fallos por codificación
en un mensaje de sesión; se corrigió el texto UTF-8. Pyright inicialmente detectó
la selección incorrecta del intérprete y dos tipos en pruebas; se corrigieron sin
silenciar diagnósticos ni debilitar controles.
Una corrida integrada detectó una ruta de importación faltante en el helper de
pruebas; se corrigió antes de repetir la suite. La ejecución siguiente aprobó
48 pruebas en 63.424 s. La verificación final incorpora además el cierre de sesión
tras reautenticación en otra pestaña.

## Archivos de la implementación

- Backend: `backend/security.py` (nuevo), `backend/app.py`, `backend/database.py`.
- Navegador: `backend/static/app.js`, `contactos.js`, `panel.js`, `login.js` (nuevo)
  y `sesion.js` (nuevo).
- Plantillas: `backend/templates/index.html`, `contactos.html`, `panel.html`,
  `login.html` (nuevo) y `sesion.html` (nuevo).
- Simulador: `simulador/pulsera.py`, `simulador/cola.py` (ruta opcional aislada).
- Pruebas existentes: `tests/test_alerta_web.py`, `test_cola_rechazada.py`,
  `test_contrato_api.py`, `test_fecha_evento.py`, `test_fecha_evento_web.py`.
- Pruebas nuevas: `tests/seguridad_helpers.py`, `tests/test_seguridad.py`,
  `tests/test_seguridad_web.py`.
- Configuración y documentación: `pyrightconfig.json`, `README.md`,
  `docs/SEC-01.md` (nuevo), `docs/bitacora.md`, este informe (nuevo).

## Corrección del timeout de sesión

Alcance autorizado: únicamente el bloqueo del flujo SOS al esperar la sesión,
su recuperación y las respuestas tardías. Se conservaron las 49 pruebas existentes
y se agregaron seis métodos en `tests/test_seguridad_web.py`, sin duplicar casos.

### Evidencia previa a la corrección

Primero se agregó y ejecutó la prueba de consulta sin respuesta contra el código
original. Resultado: **1 prueba, 1 fallo en 8.672 s**, salida 1. Tras avanzar el
reloj del navegador hasta 10000 ms, se esperaba REGISTRO NO CONFIRMADO, pero se
obtuvo REGISTRANDO SOLICITUD. Registro: `%TEMP%\abrazo-sec01-timeout-rojo.txt`.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_seguridad_web.py -k test_timeout_consulta_sesion_conserva_pendiente -v
```

Después de corregir las esperas, la misma prueba aprobó. Se amplió además para
comprobar recuperación en la misma página y conservación de un dispositivo
distinto del predeterminado. Registro: `%TEMP%\abrazo-sec01-timeout-verde.txt`.

### Casos adicionales

Todos los nombres siguientes tienen el prefijo `test_` y usan Playwright con
reloj controlado, credenciales ficticias y SQLite temporal.

| Caso | Evidencia |
|---|---|
| `timeout_consulta_sesion_conserva_pendiente` | GET de sesión abierto: a 9999 ms sigue esperando y a 10000 ms recupera la interfaz; conserva evento, fecha y dispositivo `seguimiento`; reintento explícito crea una sola alerta. |
| `timeout_envio_sos_sin_respuesta_conserva_y_recupera` | POST sin respuesta: timeout, pendiente intacto y navegación recuperada; reenvío válido conserva datos y crea una sola fila. |
| `timeout_presupuesto_unico_para_sesion_y_envio` | Consume 6000 ms en sesión y solo dispone de 4000 ms restantes para el POST: no reinicia el plazo entre etapas. |
| `timeout_sesion_tardia_no_interfiere_con_reintento` | Una sesión vieja llega mientras la consulta del reintento está abierta: no dispara un POST ni modifica el pendiente; solo la respuesta actual permite enviar. |
| `timeout_sos_tardio_no_confirma_intento_posterior` | El servidor ya guardó el primero (201), pero la respuesta queda retenida; el reintento devuelve 200. Liberar la respuesta antigua no cambia la interfaz ni borra el pendiente del intento activo. |
| `timeout_incluye_lectura_json_y_descarta_cuerpo_tardio` | Los encabezados ya llegaron, pero el JSON sigue pendiente: también vence a los 10 s. Un cuerpo viejo no confirma el reintento y los temporizadores se limpian después del éxito. |

Las respuestas tardías se obtienen del backend real de pruebas, se bufferizan y
se entregan deliberadamente después del aborto, para cubrir también resultados
ya recibidos cuya entrega quedó demorada. No se fabrican sesiones ni se omiten
autenticación, autorización o CSRF. Las solicitudes realmente sin respuesta se
prueban por separado reteniendo las rutas HTTP.

Ejecución focalizada de los seis casos: **6 aprobados en 19.138 s**, salida 0.
Registro: `%TEMP%\abrazo-sec01-timeout-casos.txt`.

### Resultado final de la corrección

- Suite completa: **55 pruebas aprobadas en 81.951 s**, salida 0: las 49 previas
  y los seis casos nuevos de timeout, sin duplicaciones ni controles desactivados.
- Pyright: **0 errores, 0 advertencias, 0 informaciones**, salida 0.
- `git diff --check`: sin errores.
- Las tres bases reales conservaron exactamente los hashes indicados abajo.
- Sin commit, push ni merge; pendiente la autorización final del usuario.

Comandos ejecutados:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_seguridad_web.py -k test_timeout -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\pyright.exe
git diff --check
Get-FileHash backend/pulsera_sos.db, backend/pulsera_sos_backup.db, simulador/pendientes.db
```

Registro completo: `%TEMP%\abrazo-sec01-timeout-suite.txt`. Tras terminar las
pruebas, Windows bloqueó la creación de procesos del sandbox (error 1909).
La lectura final del informe, Git y hashes se completó con ejecución autorizada
fuera del sandbox; no se ejecutaron operaciones SQLite sobre las bases reales.

Archivos tocados en esta corrección puntual: `backend/static/sesion.js`,
`backend/static/app.js`, `tests/test_seguridad_web.py`, `docs/SEC-01.md`,
`docs/bitacora.md` y este informe. El resto de SEC-01 se conservó.

## Huellas de bases reales antes y después del trabajo

| Archivo | SHA-256 |
|---|---|
| `backend/pulsera_sos.db` | `77FED54E19426A4F13E2113B4AA09EAB88FD20E7C5486AD9FBE99EC413B7B6B0` |
| `backend/pulsera_sos_backup.db` | `74E5455F127356A5AA89EFD4591C3940F0622C7994FEAC27CB5910071AA4338E` |
| `simulador/pendientes.db` | `7FBFFB7427F6504397A83A03AE420D8E0AB27F381B4EE3224B9D962C73072BD7` |

Estas huellas se leen a nivel de archivo, sin abrir SQLite ni ejecutar migraciones.
Las tres coincidieron exactamente después de las 49 pruebas iniciales y nuevamente
después de las 55 pruebas de la corrección del timeout.
La matriz de permisos y los riesgos de despliegue están en [SEC-01](../docs/SEC-01.md).

## Corrección P1 de salud inicial

Verificación del **25/12/2026**, rama `seguridad/sec-01`, HEAD
`8f9efbafc49965c0069ced7bab5e482b675c2c3c`. Se conservaron los cambios locales
pendientes y se completó su revisión, cobertura y documentación.

- Suite completa: **65 pruebas aprobadas en 126.301 s**, salida 0 (55 anteriores
  y 10 de salud inicial, con subcasos). SQLite temporal y Chrome headless.
- Pyright: **0 errores, 0 advertencias, 0 informaciones**, salida 0.
- `git diff --check`: sin errores.
- Hashes SHA-256 antes y después: las tres bases coinciden exactamente con la
  tabla anterior; no se abrieron con SQLite ni se ejecutaron migraciones reales.
- Sin fallos, excepciones no controladas ni `ResourceWarning` en la corrida.
- Registro completo: `%TEMP%\abrazo-sec01-salud-regresion.txt`.

`test_salud_inicial_web.py` comprueba el límite de 2999/3000 ms, disponibilidad
normal, activación y recuperación idempotente con salud bloqueada, y respuestas
tardías durante envío, tras confirmación y después del timeout. También cubre
almacenamiento no disponible o sin espacio, y salud/sesión simultáneamente sin
respuesta: recuperación del botón a los diez segundos, pendiente intacto,
respuesta de salud vencida durante otro intento y reenvío posterior del mismo
evento y fecha con una sola fila. Se adaptó la regresión offline de fecha para
consultar el indicador de conexión independiente del estado SOS.

El código local revisado ya incorporaba el plazo acordado de 3000 ms y la
espera cancelable; no fue necesario reemplazarlo. Se agregó el caso combinado
y se actualizó la documentación. La evidencia del defecto original permanece
en [el diagnóstico](defecto-salud-inicial.md), identificado como histórico.

Resultado: P1 corregido y verificado localmente. Integración a `main` pendiente
de revisión y autorización; no se ejecutaron commit, push ni merge. Pendientes
de software y límites de despliegue en [SEC-01](../docs/SEC-01.md).
