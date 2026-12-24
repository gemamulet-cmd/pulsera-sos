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
