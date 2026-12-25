# SEC-01 — Autenticación y autorización de Abrazo SOS

Base: `3bec265`, rama `seguridad/sec-01`. Trabajo local del 24/12/2026.
No requiere tablas nuevas de seguridad ni migraciones en las bases existentes.
La ejecución de pruebas usa SQLite temporal y credenciales ficticias.

## Identidades y permisos

Cada cuenta familiar tiene un mapa explícito `dispositivo -> contacto_id` en
`SOS_USERS_JSON`. Puede consultar y administrar contactos de esos dispositivos
y emitir SOS desde el navegador. Para hacerse cargo o actualizar una alerta,
debe usar exactamente su contacto configurado; además siguen vigentes los controles
de pertenencia, responsable y transición de estado de SQLite.

Un valor `null` permite consultar, crear contactos y emitir SOS, pero no atender
ni resolver alertas. Crear un contacto no lo vincula automáticamente a una cuenta:
el operador debe verificar su ID y asignarlo en la configuración. No existe una
API pública de altas de cuentas ni de ampliación de permisos.

Cada dispositivo tiene un token independiente. El servidor almacena su hash en
`SOS_DEVICES_JSON`, y el simulador recibe el token mediante `SOS_DEVICE_TOKEN`.
Encabezados: `X-Device-ID: pulsera-demo-001` y `Authorization: Bearer <token>`.
El ID del cuerpo debe coincidir con la identidad autenticada. No se aceptan
credenciales en query strings ni campos JSON. Una cabecera inválida no puede
recurrir a una sesión web válida como alternativa.

### Matriz completa de endpoints

| Método y ruta | Anónimo | Familiar autenticado | Dispositivo autenticado | CSRF web |
|---|---|---|---|---|
| GET `/api/salud` | Sí, estado público sin datos familiares | Sí | Sí | No |
| GET `/static/<path>` | Sí, archivos públicos sin credenciales | Sí | Sí | No |
| GET `/login` | Formulario | Formulario | 403 | No |
| GET `/api/sesion` | Pre-sesión, CSRF, sin permisos familiares | CSRF, permisos propios y tiempo restante | 403 | No |
| POST `/api/login` | Credenciales + CSRF de pre-sesión | Reautenticación y rotación | 403 | Sí |
| POST `/api/logout` | 401 | Revoca sesión del servidor y borra cookie | 403 | Sí |
| GET `/` | Redirección a login | SOS para dispositivo autorizado | 403 | No |
| GET `/panel` | Redirección a login | Historial, ubicación y seguimiento propios | 403 | No |
| GET `/contactos` | Redirección a login | Contactos propios | 403 | No |
| GET `/api/alertas` | 401 | SQL filtra todos sus dispositivos autorizados | 403 | No |
| POST `/api/alertas` | 401 | Solo dispositivos autorizados | Solo dispositivo autenticado | Sí; dispositivo usa encabezados independientes |
| GET `/api/contactos?dispositivo=...` | 401 | Solo dispositivo autorizado | 403 | No |
| POST `/api/contactos` | 401 | Solo dispositivo autorizado | 403 | Sí |
| PATCH `/api/alertas/<id>/atender` | 401 | Alerta propia y contacto vinculado | 403 | Sí |
| PATCH `/api/alertas/<id>/estado` | 401 | Alerta propia, contacto vinculado y responsable | 403 | Sí |

Flask incorpora HEAD para GET y OPTIONS automáticamente; no conceden permisos
adicionales ni habilitan CORS. Las alertas ajenas y las inexistentes devuelven el
mismo 404 al intentar seguimiento. Una selección de dispositivo no autorizada en
la URL de una página devuelve 403. No hay endpoints separados para ubicaciones:
forman parte de los registros protegidos de alertas.

## Decisiones de seguridad

- Hashes `scrypt:32768:8:1`, con sal, generados y verificados por Werkzeug. No se
  implementan algoritmos criptográficos propios. Se valida el formato de hashes
  al cargar la configuración, y se rechazan contraseñas/tokens sin hash en servidor.
- Sin configuración válida, las rutas privadas y de sesión devuelven 503. El
  arranque directo termina antes de inicializar tablas. No hay modo sin autenticación.
- Cookie firmada por Flask que contiene únicamente un identificador aleatorio de
  sesión. Usuario, CSRF y vencimiento se guardan en memoria del servidor. Login
  rota el identificador y CSRF; logout revoca la sesión, incluso si se copió su cookie.
- Vencimiento absoluto: 1800 segundos por defecto, configurable entre 60 y 86400.
  La actividad no lo extiende. Pre-sesiones de login duran 300 segundos. Reiniciar
  el proceso revoca todas las sesiones. Se eliminan entradas vencidas en solicitudes
  posteriores; se limita la creación de pre-sesiones a 10000 entradas.
- CSRF sincronizado por sesión para login, logout y todas las escrituras web.
  Se obtiene con GET `/api/sesion` y se envía en `X-CSRF-Token`. Se mantiene solo
  en memoria JavaScript, nunca en HTML, logs, URL o localStorage. Se rechazan
  `Origin` distinto del origen de la aplicación y `Sec-Fetch-Site: cross-site`.
- Cookie `HttpOnly`, `SameSite=Lax`, sin Domain. `Secure` en producción, HTTP
  permitido únicamente por configuración explícita de desarrollo. La cookie es
  de sesión del navegador; su validez real se controla también en servidor.
- Respuestas `Cache-Control: no-store`, CSP sin scripts inline, prohibición de
  iframes, `nosniff` y `Referrer-Policy: no-referrer`; HSTS en respuestas HTTPS de
  producción. El navegador recarga páginas restauradas desde bfcache y oculta las
  pantallas privadas al vencer la sesión o recibir rechazo de autenticación.
- Login limitado a 5 intentos por IP por ventana de 60 segundos, incluyendo
  accesos correctos. Error genérico para usuario inexistente o contraseña errónea.
  Cuerpo HTTP limitado a 16 KiB. El límite de login no bloquea la emisión de SOS
  con una sesión vigente ni las credenciales independientes de dispositivos.

Fuentes: [seguridad en Flask](https://flask.palletsprojects.com/en/stable/web-security/),
[hashes de Werkzeug](https://werkzeug.palletsprojects.com/en/stable/utils/#werkzeug.security.generate_password_hash),
[protección CSRF de OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

## Contrato y recuperación

Se conservan HTTP 201 para creación y 200 para repetición, `repetida`, el ID y
la deduplicación por `(dispositivo, evento_id)`. `fecha` sigue siendo la primera
recepción y `fecha_evento` la activación informada; ubicación y seguimiento
persistidos no cambian en un reintento. Continúa la compatibilidad con eventos
sin `fecha_evento` y pendientes anteriores.

La respuesta web mantiene todos los campos anteriores. La respuesta al dispositivo
es un comprobante con `id`, `dispositivo`, `evento_id`, `fecha`, `fecha_evento`,
`latitud`, `longitud`, `precision_m`, `fecha_ubicacion`, `origen_ubicacion`,
`repetida` y `advertencia`. Excluye estado de seguimiento, responsable y fechas
de atención, incluso al repetir un evento atendido. Esta reducción deliberada
evita convertir el POST idempotente en una consulta de información familiar.

El navegador guarda únicamente ID de evento y fecha de activación en localStorage
por dispositivo. Un 401/403 conserva esos datos, muestra sesión requerida y exige
una acción explícita para reingresar/reintentar. El enlace de reingreso conserva
el dispositivo seleccionado. Nunca se borra un pendiente sin comprobar la
respuesta 201/200 y la correspondencia de ID, evento y dispositivo.

El simulador conserva toda la cola ante 401/403 o configuración de credenciales
ausente. Detiene esa ejecución sin marcar el evento como rechazado. Tras corregir
las variables se ejecuta nuevamente con el mismo evento y fecha. Los demás errores
transitorios tienen hasta tres pasadas, con pausas de cinco segundos, y conservan
los pendientes. Los errores 4xx definitivos de contenido siguen quedando como
rechazados para revisión. No sigue redirecciones HTTP, para no reenviar tokens.

## Configuración local aislada (PowerShell)

Los siguientes valores son **ficticios, públicos y solo para una demostración local**.
Las variables deben existir antes de importar `app` o iniciar el simulador. `.env`
y `.env.*` ya están excluidos de Git; la aplicación no los carga automáticamente.
El backend no necesita conocer `SOS_DEVICE_TOKEN`, solo el hash correspondiente.

```powershell
$env:SOS_ENV = 'development'
$env:SOS_SECRET_KEY = 'SECRETO-FICTICIO-SOLO-DEMO-LOCAL-1234567890'
$env:SOS_SESSION_SECONDS = '1800'
$hashUsuarioDemo = & .\.venv\Scripts\python.exe -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('clave-ficticia-solo-demo'))"
$hashPulseraDemo = & .\.venv\Scripts\python.exe -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('token-ficticio-unico-pulsera-demo-001'))"
$env:SOS_USERS_JSON = @{ familia_demo = @{ password_hash = $hashUsuarioDemo; dispositivos = @{ 'pulsera-demo-001' = $null } } } | ConvertTo-Json -Compress -Depth 5
$env:SOS_DEVICES_JSON = @{ 'pulsera-demo-001' = $hashPulseraDemo } | ConvertTo-Json -Compress

# Bases nuevas fuera del repositorio; no apuntar a las tres bases existentes.
$carpetaDemoSOS = Join-Path ([System.IO.Path]::GetTempPath()) ('abrazo-sec01-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $carpetaDemoSOS | Out-Null
$env:SOS_DB_PATH = Join-Path $carpetaDemoSOS 'servidor-demo.db'
$env:SOS_QUEUE_DB_PATH = Join-Path $carpetaDemoSOS 'cola-demo.db'

# Ejecutar solo cuando se quiera iniciar la demostración aislada.
.\.venv\Scripts\python.exe backend/app.py
```

Abrir `http://127.0.0.1:5000/login` e ingresar como `familia_demo` con
`clave-ficticia-solo-demo`. Crear un contacto ficticio. Para habilitar seguimiento,
consultar su ID en la API autenticada, reemplazar `$null` por ese ID en el mapa
de permisos y reiniciar el servidor conservando `SOS_DB_PATH`. Ese reinicio cierra
las sesiones: volver a ingresar. Nunca asumir que el ID es 1 en una base existente.

En otra terminal, definir la misma ruta **temporal** de cola y estas variables:

```powershell
$env:SOS_ENV = 'development'
$env:SOS_API_URL = 'http://127.0.0.1:5000/api/alertas'
$env:SOS_DEVICE_ID = 'pulsera-demo-001'
$env:SOS_DEVICE_TOKEN = 'token-ficticio-unico-pulsera-demo-001'
# SOS_QUEUE_DB_PATH debe ser la ruta temporal elegida arriba.
.\.venv\Scripts\python.exe simulador/pulsera.py
```

Sin `SOS_DB_PATH`/`SOS_QUEUE_DB_PATH` se conservan las rutas históricas de bases del
proyecto. **No se ejecutaron estos comandos de demostración ni migraciones reales
durante SEC-01**. Las pruebas parchean ambas rutas a directorios temporales antes
de inicializar tablas, independientemente de las variables del entorno del usuario.

### Producción con HTTPS

Usar `SOS_ENV=production` (valor predeterminado), una clave de sesión aleatoria
exclusiva de al menos 32 caracteres, contraseñas privadas y un token aleatorio
diferente por cada dispositivo. Provisionar mediante un gestor de secretos o
variables protegidas del servicio. Generar hashes con Werkzeug fuera de logs e
historial de comandos. Nunca reutilizar los ejemplos de esta guía.

La aplicación rechaza HTTP para login, sesión, páginas privadas y API protegida.
No redirige un POST con credenciales desde HTTP: el cliente debe usar HTTPS desde
el comienzo. El simulador solo permite HTTP en loopback con entorno development.
Cookies Secure no funcionan en una conexión HTTP normal.

Utilizar servidor WSGI y TLS configurados para informar correctamente
`wsgi.url_scheme=https`, con validación de certificados. No se instaló `ProxyFix`
ni se confía automáticamente en `X-Forwarded-Proto`/`X-Forwarded-For`. Si hay proxy,
su topología y cabeceras de confianza deben configurarse y verificarse antes del
despliegue. Restringir hosts y red de acceso en ese frente. No usar el servidor
de desarrollo Flask, debug ni un túnel público como despliegue de producción.

## Corrección puntual: timeout integral del SOS web

En la revisión final se reprodujo un bloqueo no cubierto por las primeras 49
pruebas: si GET `/api/sesion` no respondía, `sosFetch()` esperaba indefinidamente
la promesa compartida. El AbortController del SOS solo alcanzaba el POST, que
todavía no se había iniciado. El pendiente permanecía guardado, pero la pantalla
seguía en REGISTRANDO SOLICITUD, sin permitir reintentar.

Se incorporó primero `test_timeout_consulta_sesion_conserva_pendiente` y se ejecutó
contra el código sin corregir: falló exactamente en esa condición. La corrección
posterior se limita a `backend/static/sesion.js`, `backend/static/app.js`, las
pruebas web y esta documentación; no cambia backend, permisos, credenciales ni
protección CSRF.

Cada activación tiene un único presupuesto de **10000 ms desde el inicio del
intento**, compartido por la espera de sesión, el POST y la lectura del JSON de
confirmación. La señal cancela las esperas además de las solicitudes HTTP.
Cuando una consulta de sesión pendiente se cancela, se aborta y se descarta su
referencia; el siguiente intento puede iniciar una consulta nueva. Una sesión ya
cargada sigue usando su CSRF normal y conserva los controles de expiración.

Al vencer el plazo se muestra REGISTRO NO CONFIRMADO, se rehabilita SOS para un
reintento explícito y se recuperan los controles de navegación. Se conserva
exactamente el contenido original de localStorage, con `evento_id` y
`fecha_evento`; el dispositivo continúa identificado por la clave
`sos-pendiente-<dispositivo>` y por el contexto autorizado de la página. No se
genera otro evento ni se borra el pendiente por un timeout.

Las esperas solo pueden completarse una vez; se eliminan sus listeners de
cancelación y se consumen resoluciones/rechazos tardíos sin efectos de interfaz.
Una consulta de sesión antigua no puede reemplazar la consulta posterior ni
reprogramar su estado. Antes de enviar o confirmar se vuelve a verificar la
cancelación. La confirmación continúa exigiendo HTTP 201/200 y un JSON con ID
positivo, evento y dispositivo coincidentes.

Cancelar en el navegador no deshace una operación que el servidor ya guardó.
Por eso el reintento conserva el mismo evento: si el primero llegó, devuelve 200
y la misma fila; si no llegó, devuelve 201. Las pruebas demoran respuestas reales
del servidor para verificar ambas situaciones y que una respuesta tardía no
confirme un intento posterior.

Evidencia roja/verde y seis casos adicionales en
[pruebas de SEC-01](../tests/pruebas-seguridad.md#corrección-del-timeout-de-sesión).

## Corrección P1: salud inicial independiente del SOS

Revisión del 25/12/2026 sobre HEAD `8f9efba`, conservando el trabajo local.
La lectura del pendiente y la habilitación del SOS ocurren antes de consultar
`/api/salud`. El indicador de conexión tiene un plazo de **3 segundos** y nunca
modifica el botón, mensaje, pendiente ni estado de registro. Un éxito de salud
solo informa disponibilidad; no confirma una alerta.

Al vencer ese plazo se aborta la consulta y se muestra CONEXIÓN NO CONFIRMADA.
La espera cancelable descarta respuestas tardías incluso si la promesa de fetch
se resuelve después de abortar. El intento SOS conserva su presupuesto separado
de diez segundos para sesión, POST y confirmación, y su reintento explícito.
Sin servidor se guarda/conserva el pendiente; su registro solo se confirma cuando
la API vuelve a responder válidamente. Esto requiere una página ya cargada y
almacenamiento local disponible; no incorpora carga inicial offline.

Evidencia y resultados en [regresión P1](../tests/pruebas-seguridad.md#corrección-p1-de-salud-inicial)
y [diagnóstico histórico](../tests/defecto-salud-inicial.md).

## Límites y riesgos pendientes

- Sesiones y límite de intentos son locales a **un proceso**. Este diseño sirve
  al prototipo; múltiples workers/instancias requieren un almacén compartido con
  expiración y revocación. Los reinicios fuerzan login y reinician los límites.
- El límite por IP puede afectar a familiares detrás del mismo NAT. Se requiere
  protección de tráfico en el despliegue; no se probó resistencia a denegación
  de servicio ni ataques distribuidos. Verificar hashes scrypt consume recursos.
- Las cuentas y vínculos se administran por configuración, sin alta pública,
  recuperación de contraseña, MFA ni gestión web de permisos. Cambiar/revocar
  credenciales exige actualizar variables y reiniciar, lo que revoca sesiones.
- Una cuenta autorizada puede crear contactos de su dispositivo. La pertenencia
  inicial y la asociación al contacto son responsabilidad del operador. No hay
  validación de identidad real de familiares ni enrolamiento de hardware.
- En navegador compartido, un pendiente no secreto puede permanecer tras logout.
  Solo podrá enviarlo una cuenta con permiso para ese dispositivo. El borrado de
  almacenamiento del navegador puede perderlo. No hay modo público de SOS nuevo
  desde una página aún no cargada: requiere login; una página abierta conserva
  pendientes offline o tras caducidad.
- CSP y renderizado con `textContent` reducen exposición, pero no constituyen
  una auditoría completa de XSS. SQLite/respaldos necesitan permisos del sistema
  operativo y protección de copias. No se cifraron ni tocaron las bases reales.
- Pruebas HTTPS verifican el comportamiento Flask con contexto HTTPS; no son
  una validación de certificados, proxy, infraestructura o despliegue real.
- Se conservan las limitaciones del prototipo: sin avisos reales ni validación
  como sistema de emergencias. Hardware y aplicación móvil quedan fuera de SEC-01.

Resultados y evidencia: [pruebas de SEC-01](../tests/pruebas-seguridad.md).

### Pendientes de software antes de integrar o desplegar

- Integración: revisar el diff local y autorizar por separado commit, push y
  merge a `main`. La corrección P1 no modifica autenticación ni el contrato API.
- Despliegue: configurar y validar WSGI, HTTPS, proxy de confianza, secretos,
  permisos de archivos y respaldo/restauración. Las bases reales no se migraron.
- Escalado: sustituir sesiones y límite de login en memoria por un almacén
  compartido antes de usar varios procesos o instancias.
- Evolución funcional: gestión de cuentas y recuperación de acceso, avisos
  reales y aplicación móvil siguen pendientes; no forman parte de esta corrección.
- Offline: abrir la aplicación desde cero requiere servidor y login; la
  conservación local funciona sobre una página cargada y depende del navegador.

Estos pendientes de despliegue y evolución no quedan resueltos por aprobar la
regresión del prototipo. Firmware y hardware no se abordaron en esta revisión.
