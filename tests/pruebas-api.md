# Pruebas funcionales del backend

## Fecha: 20/12/2026

### Entorno
- Python 3.14.4
- Flask 3.1.3
- SQLite
- Windows
- Visual Studio Code

## Resultados

| ID | Prueba | Resultado |
|---|---|---|
| API-001 | Disponibilidad del servidor | PASS |
| API-002 | Consulta inicial sin alertas | PASS |
| API-003 | Registro de alerta SOS | PASS |
| API-004 | Recuperación de alertas | PASS |
| API-005 | Validación de dispositivo obligatorio | PASS |
| API-006 | Persistencia tras reiniciar | PASS |

## Observaciones

Se registró correctamente una alerta del
dispositivo pulsera-demo-001 con ID 1.

El sistema rechaza solicitudes sin dispositivo.

Las pruebas corresponden al entorno local.
El envío real de notificaciones aún no está implementado.

## Evidencia de CON-01 — 23/12/2026

Estado: corregido y verificado localmente, sin commit ni push.

### Contrato verificado

La creación devuelve HTTP 201 con `repetida: false`; el reintento del
mismo dispositivo y evento devuelve HTTP 200 con `repetida: true`.
Ambas respuestas incluyen todos los campos del registro SQLite y
`advertencia`, cuyo valor es null cuando no corresponde una advertencia.
Los reintentos no duplican ni sobrescriben el registro, incluso después
de asignar responsable y completar las transiciones hasta `resuelta`.

`advertencia` corresponde a la ubicación de la solicitud actual y no se
persiste. Una ubicación inválida no impide registrar el SOS: sus campos
quedan en null y se informa la advertencia. Una precisión inválida queda
en null, conservando las coordenadas válidas y el comportamiento previo.

La ejecución inicial detectó 1 fallo entre 3 pruebas: los cambios locales
aceptaban latitud 999. Se restauraron los límites inclusivos de latitud
[-90, 90] y longitud [-180, 180], y se corrigió la indentación. Se mantienen
las exclusiones de booleanos y valores no finitos.

### Cobertura de tests/test_contrato_api.py

| Prueba | Qué valida | Resultado |
|---|---|---|
| `test_con_01_sin_ubicacion` | Mismos campos y datos persistidos, 201/200, indicador de repetición y un único registro sin ubicación. | PASS |
| `test_con_01_ubicacion_valida` | Contrato común con coordenadas y precisión válidas, sin advertencia ni duplicación. | PASS |
| `test_con_01_ubicacion_invalida` | Latitud 999 genera advertencia; creación y repetición mantienen el mismo contrato y registro. | PASS |
| `test_coordenadas_invalidas` | Booleanos, null, texto, colecciones, valores fuera de rango, NaN e infinitos generan advertencia y campos de ubicación nulos. | PASS |
| `test_limites_coordenadas_y_precision_valida` | Acepta los extremos geográficos, cero y precisión entera o decimal no negativa. | PASS |
| `test_precision_invalida_conserva_coordenadas` | Precisión inválida se devuelve y persiste como null sin perder coordenadas válidas. | PASS |
| `test_formato_ubicacion_invalido` | Una lista como ubicación genera advertencia de formato y conserva el contrato al repetir. | PASS |
| `test_reintento_conserva_datos_y_seguimiento_registrados` | Reintentos con ubicación distinta o inválida conservan íntegramente el registro resuelto, responsable y fechas. | PASS |
| `test_contactos_campos_invalidos` | Campos vacíos, espacios y tipos incorrectos devuelven 400 sin registrar contactos para el dispositivo. | PASS |
| `test_contactos_telefono_normalizacion_y_duplicados` | Recorta espacios, registra con 201, rechaza duplicados con 409 y teléfonos inválidos con 400. | PASS |
| `test_contacto_id_rechaza_booleanos_y_no_enteros_positivos` | Atender y cambiar estado requieren contacto_id entero positivo; tipos y valores inválidos devuelven 400. | PASS |

### Ejecución de regresión

Comando ejecutado desde la raíz del proyecto con el entorno `.venv`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Resultado de la nueva ejecución del 23/12/2026 (código de salida 0):

```text
test_ui_08 ... ok
test_migracion_cola ... ok
test_sim_03 ... ok
test_con_01_sin_ubicacion ... ok
test_con_01_ubicacion_invalida ... ok
test_con_01_ubicacion_valida ... ok
test_contacto_id_rechaza_booleanos_y_no_enteros_positivos ... ok
test_contactos_campos_invalidos ... ok
test_contactos_telefono_normalizacion_y_duplicados ... ok
test_coordenadas_invalidas ... ok
test_formato_ubicacion_invalido ... ok
test_limites_coordenadas_y_precision_valida ... ok
test_precision_invalida_conserva_coordenadas ... ok
test_reintento_conserva_datos_y_seguimiento_registrados ... ok

Ran 14 tests in 13.781s

OK
```

El listado anterior resume los resultados de unittest y omite los logs
HTTP y mensajes del simulador. El HTTP 400 y el mensaje de alerta rechazada
observados en SIM-03 son parte del caso negativo esperado, no un fallo
de la suite. UI-08 se ejecutó con Playwright y Chrome en modo headless.

En la verificación anterior, el comando de contrato aislado
`python -m unittest discover -s tests -p test_contrato_api.py -v` aprobó
las 11 pruebas. La suite completa con el Python global tuvo un error de
importación por falta de Playwright; la ejecución en `.venv` lo resolvió
sin cambiar pruebas ni instalar dependencias.

### Aislamiento y alcance

Las pruebas usan `TemporaryDirectory` y reemplazan `database.DB_PATH`;
las de cola también reemplazan `cola.DB_PATH`. No se modificaron ni
eliminaron registros reales. No se ocultaron advertencias ni se cambiaron
las pruebas existentes de SIM-03 o UI-08. La integración móvil/hardware
y las pruebas manuales no forman parte de esta evidencia.

### Revisión de tipos previa al commit — 23/12/2026

Pyright 1.1.414 reprodujo en una copia temporal de `HEAD:backend/app.py`
los tres diagnósticos `reportOptionalMemberAccess` de `strip()` en
`crear_contacto()` (además de seis diagnósticos de coordenadas y precisión
ya resueltos por los cambios de CON-01). La validación con `all(...)` no
estrechaba los tipos individuales para el analizador.

Se reemplazó por comprobaciones explícitas de `isinstance(..., str)` y
contenido no vacío para dispositivo, nombre y teléfono, con cortocircuito.
Se conservan el mensaje de error, los códigos HTTP y la normalización.
No se desactivaron diagnósticos ni se modificó pyrightconfig.json.

```powershell
.\.venv\Scripts\python.exe -m pyright --pythonpath .\.venv\Scripts\python.exe backend/app.py
```

Resultado sobre el archivo corregido: `0 errors, 0 warnings, 0 informations`.
Pyright se instaló en `.venv` como herramienta de comprobación; no se
modificaron los archivos de dependencias del proyecto. Esta comprobación
se realizó por CLI, sin inspeccionar el panel de Pylance del editor.

Se volvió a ejecutar la suite completa con el mismo comando de regresión:

```text
Ran 14 tests in 12.560s

OK
```

Código de salida 0; se mantuvo el uso de bases temporales.

## Evidencia de CON-02 — 23/12/2026

Base de trabajo: commit `aa7ae2f`. Estado: implementado y verificado
localmente; sin commit ni push de CON-02.

### Contrato y decisiones

- `fecha` conserva su significado: recepción original por el servidor, en UTC.
- `fecha_evento` es la activación informada por el dispositivo, normalizada
  a UTC. Se agrega como columna TEXT nullable mediante la migración
  idempotente existente en `crear_tabla()`, sin rellenar registros históricos.
- El perfil ISO 8601 admitido usa fecha calendario extendida
  `AAAA-MM-DDTHH:MM[:SS[.fracción]]` y zona obligatoria `Z` o `±HH:MM`.
  También admite coma decimal. Se validan calendario, hora y desplazamiento;
  fechas imposibles o cuya conversión desborda el rango de datetime no se guardan.
  Ejemplo: `2026-12-23T09:30:00-03:00` se guarda como
  `2026-12-23T12:30:00+00:00`.
- Campo omitido o null: `fecha_evento: null`, sin advertencia ni fecha inventada.
- Fecha inválida: el SOS se registra con fecha_evento null y advertencia
  `Fecha de evento inválida: se requiere ISO 8601 con zona horaria`.
  Si hay un problema de ubicación, se conservan ambos avisos separados por `; `.
- Se mantiene CON-01: mismos campos al crear/repetir, HTTP 201/200,
  `repetida: false/true` y `advertencia` string o null.
  La advertencia describe la solicitud actual; la fila devuelta es la persistida.
- El reintento no actualiza ninguna columna, incluso si propone otra fecha
  o intenta completar una fecha histórica desconocida.
- El simulador genera la fecha en activar_sos() y guarda el JSON completo
  en su cola antes del envío. El esquema de cola no requiere cambios.
- El navegador conserva la clave `sos-pendiente-pulsera-demo-001`, pero las
  activaciones nuevas guardan `{evento_id, fecha_evento}` como un único JSON
  antes del POST. Un pendiente antiguo que contiene solo el ID se reenvía
  con fecha_evento null. Solo se elimina tras confirmación válida y si el valor
  almacenado sigue siendo el mismo. Un pendiente corrupto no se sobrescribe.
- El botón SOS se habilita también cuando falla la consulta de salud, para
  guardar la activación sin conexión. Los reintentos se realizan al volver
  al inicio y pulsar SOS. Esto requiere tener la página cargada: no se añadió
  un service worker ni capacidad de cargar por primera vez la web sin conexión.
- El panel distingue activación según dispositivo y recepción por servidor,
  ambas mostradas en la zona local del navegador. Una fecha desconocida se
  muestra como `No disponible`, nunca como 1970. La hora del dispositivo es
  informativa y puede ser incorrecta; no modifica la prioridad por estado e ID.

### Pruebas nuevas

| Archivo / prueba | Evidencia | Resultado |
|---|---|---|
| test_fecha_evento.py / test_normalizacion_zonas_horarias | Z, -03:00, +05:30, +14:00 y hora sin segundos convergen al mismo UTC. | PASS |
| test_fecha_evento.py / test_fracciones_y_cambio_de_dia | Milisegundos y conversión al día siguiente. | PASS |
| test_fecha_evento.py / test_fechas_invalidas_no_pierden_emergencia | 15 entradas inválidas, incluyendo sin zona, tipos incorrectos, fechas imposibles y desbordamientos; 201/200 uniformes y null persistido. | PASS |
| test_fecha_evento.py / test_advertencias_fecha_y_ubicacion_se_conservan | Conserva simultáneamente ambos avisos. | PASS |
| test_fecha_evento.py / test_solicitudes_anteriores_y_null | Clientes anteriores y null explícito; un reintento nuevo no completa la fecha histórica. | PASS |
| test_fecha_evento.py / test_reintento_no_modifica_ninguna_fecha | Recepción controlada distinta de activación; reintentos con fecha distinta, omitida o inválida no cambian SQLite. | PASS |
| test_fecha_evento.py / test_migracion_compatible_sin_perdida | Base temporal antigua conserva ID, recepción, estado, responsable, atención y coordenadas; segunda migración sin cambios y nuevas inserciones correctas. | PASS |
| test_fecha_evento.py / test_simulador_sin_conexion_reapertura_y_envio_posterior | Activación con reloj controlado, fallo de red simulado, reapertura de cola, envío HTTP posterior y repetición sin duplicar. | PASS |
| test_fecha_evento_web.py / test_activacion_offline_persiste_fecha_e_id_antes_del_envio | Salud inaccesible, navegador offline, guardado local, reconexión, recarga con reloj distinto y envío de los valores originales. | PASS |
| test_fecha_evento_web.py / test_pendientes_anteriores_sin_fecha_y_sin_duplicados | ID antiguo pendiente y otro ya recibido: 201/200, null y limpieza tras confirmación. | PASS |
| test_fecha_evento_web.py / test_no_envia_si_no_puede_persistir_fecha_e_id | Fallo de localStorage impide el POST y no crea filas. | PASS |
| test_fecha_evento_web.py / test_pendiente_corrupto_no_se_reemplaza | No sobrescribe ni envía el pendiente corrupto. | PASS |
| test_fecha_evento_web.py / test_panel_distingue_fechas_y_no_prioriza_reloj_dispositivo | Horas locales diferenciadas, null visible y fecha de 2099 sin alterar prioridad. | PASS |

Se conservaron las 14 pruebas anteriores. En UI-08 se actualizó la lectura
de localStorage al formato JSON y se reforzó la prueba: comprueba que ID y
fecha están persistidos antes de dejar pasar cada POST, y que la fecha no
cambia después de una respuesta perdida. Se mantienen las comprobaciones
de ID, códigos 201/200/201, cantidad de registros y nueva emergencia independiente.

### Ejecución final

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```text
Ran 27 tests in 21.193s

OK
```

14 pruebas de regresión y 13 nuevas; código de salida 0. Las pruebas web
usan Playwright y Chrome headless, y comprueban que no haya errores de página.

```powershell
.\.venv\Scripts\python.exe -m pyright --pythonpath .\.venv\Scripts\python.exe
```

```text
0 errors, 0 warnings, 0 informations
```

Pyright se ejecutó sobre el proyecto completo. Inicialmente detectó una
variable posiblemente no inicializada en la prueba nueva de compatibilidad;
se corrigió explícitamente, sin desactivar diagnósticos. `git diff --check`
también quedó sin errores tras limpiar espacios al final de una línea.

Todas las conexiones SQLite de las pruebas apuntaron a TemporaryDirectory
mediante parches de DB_PATH. No se ejecutó el arranque de la aplicación
contra la base real ni se aplicó allí la migración. Los logs incluyen el
400 esperado de SIM-03 y 404 de favicon.ico (recurso no existente); no
representan fallos de las pruebas ni se ocultaron advertencias.
