
# Bitácora de desarrollo - Pulsera SOS

## Jornada 1 - 20/12/2026

Desarrolladora: Gema Mulet
Evento: Cosmo Hacks 2026
Ubicación: San Juan, Argentina

### Electrónica
- Simulación de ESP32 DevKit C V4 en Wokwi.
- Pulsador SOS conectado al GPIO 18.
- LED rojo conectado al GPIO 23.
- Resistencia de 330 ohmios.
- Apagado automático del LED a los 3 segundos.

### Programación
- Lectura de entradas digitales.
- Control de salidas digitales.
- Detección de cambios de estado.
- Temporización mediante millis().
- Corrección de mensajes SOS repetidos.

### Incidencias resueltas
- Polaridad invertida del LED.
- Error de sintaxis JSON.
- Activación accidental del modo de contornos en Figma.

### Control de versiones
- Creación del repositorio público.
- Documentación README.
- Subida de firmware y circuito.
- Registro de pruebas funcionales.

### Diseño UX/UI
- Diseño de pantalla inicial.
- Diseño de solicitud SOS pendiente.
- Botón de emergencia de alto contraste.
- Prototipo interactivo mediante Figma.

### Pruebas de navegación

| ID | Prueba | Estado |
|---|---|---|
| UI-001 | Visualizar pantalla inicial | PASS |
| UI-002 | Pulsar SOS | PASS |
| UI-003 | Visualizar solicitud pendiente | PASS |
| UI-004 | Cancelar y regresar al inicio | PASS |

### Próximas tareas
- Backend Python y Flask.
- Base de datos SQLite.
- Aplicación móvil.
- Integración Bluetooth.
- Montaje físico.
- Diseño de carcasa 3D.
- Pruebas integrales.

### Uso de IA

ChatGPT colaboró en orientación técnica,
explicaciones, generación de código, resolución
de errores, diseño y documentación.

### Limitaciones

El circuito se probó en simulación.
Figma permite probar la navegación visual,
pero todavía no envía alertas reales.

### Desarrollo del backend

- Configuración del entorno virtual de Python.
- Instalación de Flask.
- Implementación de la API REST.
- Integración con SQLite.
- Registro y consulta de alertas SOS.
- Validación de datos de entrada.
- Ejecución de pruebas funcionales.
- Configuración de dependencias y .gitignore.
### Integración del frontend

- Implementación de la interfaz con HTML y CSS.
- Integración de JavaScript con la API REST.
- Adaptación del diseño creado en Figma.
- Registro de alertas mediante el botón SOS.
- Verificación de registros en SQLite.
- Ejecución de pruebas de integración.
- Primera demostración funcional del software.
## Jornada 2 - 21/12/2026

### Gestión de contactos de emergencia

- Creación de tabla de contactos en SQLite.
- Relación de contactos con dispositivos.
- Implementación de endpoints GET y POST.
- Desarrollo de interfaz para registrar contactos.
- Prevención de duplicados.
- Validación de números telefónicos.
- Ejecución de seis pruebas funcionales exitosas.
### Panel familiar

- Implementación de interfaz para familiares.
- Visualización de alertas registradas.
- Contadores de alertas y contactos.
- Actualización automática cada cinco segundos.
- Detección de interrupción del servidor.
- Recuperación automática de conexión.
- Verificación de persistencia de datos.
- Demostración integrada de los módulos de software.

### Cierre de jornada

Se completó la primera versión integrada
del prototipo de software en entorno local.
### Seguimiento y coordinación familiar

- Migración de la base de datos de alertas.
- Registro y validación de coordenadas simuladas.
- Integración de enlaces a Google Maps.
- Asignación exclusiva de un familiar responsable.
- Implementación de cambios de estado.
- Registro de fechas de atención, salida y resolución.
- Confirmación antes del cierre de una emergencia.
- Diferenciación visual de estados.
- Ordenamiento de alertas por prioridad.
- Ejecución de 16 pruebas funcionales documentadas.
### Simulación de comunicación y recuperación de alertas

- Implementación del simulador de pulsera y celular.
- Envío de solicitudes HTTP al servidor Flask.
- Migración de base de datos con identificador de evento.
- Generación automática de UUID.
- Implementación de idempotencia.
- Almacenamiento local de alertas pendientes mediante SQLite.
- Reintentos automáticos ante fallos de conexión.
- Recuperación de solicitudes después de cerrar el simulador.
- Simulación de confirmación perdida sin duplicar alertas.
- Ejecución de diez casos de prueba funcionales.

Resultado: integración local funcional del simulador,
backend, bases de datos y panel familiar.
## Jornada 3 - 23/12/2026

### Auditoría y aseguramiento de calidad

- Revisión integral del prototipo de software.
- Corrección del defecto SIM-03.
- Implementación de pruebas automatizadas con unittest.
- Uso de bases de datos temporales para pruebas.
- Validación de migraciones SQLite.
- Corrección de advertencias de Python y Pylance.

Resultado: 2 pruebas automatizadas aprobadas.
### Automatización de pruebas web

- Corrección del defecto UI-08.
- Integración de Playwright para pruebas de navegador.
- Validación de idempotencia desde la interfaz web.
- Creación de requirements-dev.txt.
- Ejecución conjunta de pruebas de regresión.

Resultado: 3 pruebas automatizadas aprobadas.

### Verificación de CON-01

- Conservados los cambios locales de unificación de respuestas de alertas.
- Creación: HTTP 201 y `repetida: false`; repetición: HTTP 200 y
  `repetida: true`. Ambas respuestas incluyen los campos de SQLite y
  `advertencia` (null si no corresponde).
- Los datos de la alerta se obtienen del registro persistido, incluso si
  el reintento cambia la ubicación o la alerta ya tiene seguimiento.
  `advertencia` describe la ubicación recibida en la solicitud actual;
  no es un campo persistido ni modifica la alerta existente.
- Corregida la indentación de validaciones y restaurados los límites
  inclusivos de latitud [-90, 90] y longitud [-180, 180]. Se excluyen
  booleanos y valores no finitos. La precisión inválida queda en null
  sin descartar coordenadas válidas, conservando el comportamiento previo.
- Revisadas las validaciones de contactos sin necesidad de cambiarlas.
- Ampliado test_contrato_api.py de 3 a 11 pruebas, con subcasos para
  coordenadas, precisión, contactos y conservación del seguimiento.
- Todas las pruebas usan bases temporales; no se modificaron registros reales.

Validación ejecutada el 23/12/2026:

- `python -m unittest discover -s tests -p test_contrato_api.py -v`:
  inicialmente 1 fallo de 3 (latitud 999 aceptada); tras la corrección,
  11 pruebas aprobadas.
- `python -m unittest discover -s tests -v`: el Python global no pudo
  importar Playwright; 13 pruebas aprobadas y 1 error de importación.
- `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`:
  14 pruebas aprobadas, incluidas SIM-03, migración de cola y UI-08
  con Playwright/Chrome.
- `git diff --check`: sin errores de espacios.

CON-01 verificado. Sin commit ni push. No se avanzó a otros defectos.
Las pruebas manuales y la integración móvil/hardware quedan fuera de
esta verificación. Para ejecutar toda la suite se debe usar `.venv`,
ya que el Python global no tiene Playwright instalado.

### Revisión de tipos y cierre autorizado de CON-01

- Reproducidos con Pyright los tres diagnósticos de `strip()` sobre posibles
  None en crear_contacto() de HEAD, usando una copia temporal.
- Reemplazada la validación mediante all() por comprobaciones explícitas
  de tipo y contenido, conservando el comportamiento y sin silenciar avisos.
- Pyright sobre backend/app.py corregido: 0 errores y 0 advertencias.
- Nueva ejecución de la suite completa en .venv: 14 pruebas aprobadas
  en 12.560 segundos, con bases temporales.
- Evidencia ampliada en tests/pruebas-api.md. El usuario autorizó commit
  y push de los cuatro archivos tras estas verificaciones. Sin avanzar a CON-02.
