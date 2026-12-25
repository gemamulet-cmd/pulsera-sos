# Defecto: consulta inicial de salud bloquea el botón SOS

- Fecha: 24/12/2026.
- Rama: `seguridad/sec-01`.
- Commit revisado: `8f9efbafc49965c0069ced7bab5e482b675c2c3c`.
- Estado actual (25/12/2026): **corregido localmente; pendiente de integración**.
- Severidad propuesta: **alta (P1)**, por bloqueo de la función principal de
  solicitud de ayuda, incluso con sesión válida y API de alertas operativa.
- Alcance original: diagnóstico Playwright y documentación. La corrección
  autorizada del 25/12 se describe al final; la evidencia siguiente es histórica.

## Causa

En `backend/static/app.js`, `verificarServidor()` deshabilita el botón SOS al
iniciar y espera `fetch('/api/salud')` sin timeout ni señal de cancelación. Solo
rehabilita el botón después de recibir una respuesta o entrar al `catch` por un
error. Una solicitud que permanece pendiente no ejecuta ninguna de esas ramas.

El temporizador de diez segundos del envío SOS no interviene: se crea dentro
del manejador del clic, al que el usuario no puede acceder con el botón
deshabilitado. La lectura de un pendiente desde localStorage tampoco habilita
una alternativa mientras se espera la consulta de salud.

No hay un límite de espera definido por la aplicación en este punto. La prueba
observó cinco minutos simulados sin recuperación; mientras el fetch siga
pendiente, el código mantiene el bloqueo. Esto no demuestra una espera infinita
del navegador: este podría terminar la conexión por sus propios mecanismos.

## Método de reproducción

Se ejecutaron dos casos diagnósticos mediante un script temporal por stdin, sin
agregar ni modificar archivos Python o JavaScript del repositorio:

1. Reutilizar el montaje de `TestSeguridadWeb`: SQLite en `TemporaryDirectory`,
   servidor Flask de loopback en puerto efímero y Chrome headless con Playwright.
2. Autenticar con las credenciales ficticias de pruebas mediante login real.
   Verificar que `/api/sesion` responde y la sesión está autenticada.
3. Ejecutar una vez sin pendiente y otra con este pendiente ficticio bajo
   `sos-pendiente-pulsera-demo-001`:

   ```json
   {"evento_id":"diagnostico-salud-pendiente","fecha_evento":"2026-12-20T10:00:00Z"}
   ```

4. Interceptar exclusivamente `**/api/salud` durante la carga inicial, dejando
   la ruta abierta, sin abortarla ni devolver error. El resto del tráfico sigue
   funcionando normalmente.
5. Avanzar el reloj controlado del navegador a 10, 60 y 300 segundos. Comprobar
   botón, mensaje, almacenamiento y ausencia de POST `/api/alertas`.
6. Intentar un clic normal, sin `force`: Playwright agota su plazo de 500 ms
   porque el botón sigue deshabilitado.
7. Como control, liberar la respuesta real 200 de la consulta retenida. Verificar
   que entonces se habilita SOS y un clic registra una alerta con HTTP 201.

## Resultados

| Escenario | Inicial | 10 s | 60 s | 300 s | Pendiente durante el bloqueo | POST SOS durante el bloqueo |
|---|---|---|---|---|---|---|
| Sin pendiente | Deshabilitado | Deshabilitado | Deshabilitado | Deshabilitado | Sigue ausente; no puede crearse desde el botón | 0 |
| Con pendiente | Deshabilitado | Deshabilitado | Deshabilitado | Deshabilitado | Contenido original intacto | 0 |

En todas las observaciones, el estado visible fue **Comprobando servidor...**.
No hubo errores JavaScript. La base temporal permaneció vacía hasta liberar
la consulta y activar SOS en el control posterior.

Al liberar salud:

- Sin pendiente: se mostró SERVIDOR ACTIVO, se habilitó el botón y se registró
  una alerta nueva con HTTP 201.
- Con pendiente: se mostró SOLICITUD PENDIENTE, se habilitó el botón y se envió
  exactamente el mismo evento y fecha, con `dispositivo: pulsera-demo-001`.
  Se registró una sola fila temporal con HTTP 201.

Ejecución: **2 casos diagnósticos validados en 7.335 s**, salida 0. Ese resultado
significa que ambos casos confirmaron el defecto esperado; no que esté corregido.
No se ejecutó ni modificó la suite completa de 55 pruebas de SEC-01.

Registro local: `%TEMP%\abrazo-salud-inicial-diagnostico.txt`.

## Impacto y severidad

La indisponibilidad o demora indefinida de una comprobación de salud impide
activar un SOS nuevo y reenviar uno ya guardado, aun cuando la sesión y el
endpoint de alertas funcionan. Por afectar la acción principal de ayuda y no
ofrecer recuperación automática desde esa pantalla, se clasifica como **alta
(P1)**. El pendiente previo no se pierde ni se confirma falsamente.

Comportamiento esperado al momento del diagnóstico: la comprobación inicial no
debería bloquear indefinidamente la activación o recuperación de SOS. La solución
y sus pruebas de regresión quedan pendientes de autorización; no se implementó
ningún cambio funcional en este diagnóstico.

## Integridad de las bases reales

Se leyeron hashes antes y después; las tres bases conservaron exactamente:

| Archivo | SHA-256 |
|---|---|
| `backend/pulsera_sos.db` | `77FED54E19426A4F13E2113B4AA09EAB88FD20E7C5486AD9FBE99EC413B7B6B0` |
| `backend/pulsera_sos_backup.db` | `74E5455F127356A5AA89EFD4591C3940F0622C7994FEAC27CB5910071AA4338E` |
| `simulador/pendientes.db` | `7FBFFB7427F6504397A83A03AE420D8E0AB27F381B4EE3224B9D962C73072BD7` |

En el diagnóstico original solo se agregó este informe, sin cambios de código.

## Corrección local — 25/12/2026

Se revisaron y conservaron los cambios locales de `app.js`, `index.html`,
`test_fecha_evento_web.py` y `test_salud_inicial_web.py`. La preparación del SOS
lee el pendiente y habilita el botón sin esperar `/api/salud`. La consulta solo
actualiza un indicador independiente, con timeout de **3000 ms**, abortando la
petición y cancelando la espera. Una resolución posterior al plazo se descarta.
El timeout integral del intento SOS sigue siendo **10000 ms**.

Las pruebas cubren activación y recuperación con salud sin respuesta, límite
2999/3000 ms, respuesta normal con/sin pendiente, respuesta tardía durante envío
y después de confirmación o timeout, y fallos de lectura/escritura local.
Se agregó el caso combinado de salud y sesión sin respuesta: conserva el evento,
recupera el botón a los diez segundos, ignora salud vencida durante otro intento
y registra una sola fila al recuperar sesión, enviando el mismo evento y fecha.

Resultados finales en [pruebas de seguridad](pruebas-seguridad.md#corrección-p1-de-salud-inicial).
No se hicieron commit, push ni merge; firmware y hardware quedan fuera del alcance.
