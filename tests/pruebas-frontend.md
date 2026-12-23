# Pruebas de integración del frontend

Fecha: 20/12/2026

## Resultados

| ID | Prueba | Resultado |
|---|---|---|
| FE-001 | Carga de interfaz gráfica | PASS |
| FE-002 | Comunicación con servidor | PASS |
| FE-003 | Activación del botón SOS | PASS |
| FE-004 | Registro de alerta en SQLite | PASS |
| FE-005 | Visualización de solicitud registrada | PASS |
| FE-006 | Consulta de registros | PASS |
| FE-007 | Regreso a pantalla inicial | PASS|

## Evidencias

Se visualizaron cuatro alertas registradas
correctamente, con identificadores del 1 al 4.

## Limitaciones

- Funcionamiento en entorno local.
- Sin conexión Bluetooth.
- Sin notificaciones reales a familiares.
- Gestión de contactos pendiente.
- Cancelación de alertas pendiente.
## UI-08 - Prevención de alertas duplicadas

Fecha: 23/12/2026

Defecto:
El reenvío de una solicitud sin confirmación
generaba una nueva alerta.

Corrección:
- Identificador único por evento.
- Persistencia del identificador con localStorage.
- Validación de la confirmación del servidor.
- Reutilización del identificador ante reintentos.
- Tiempo máximo de espera de respuesta.

Pruebas automatizadas con Playwright:
- Registro con pérdida de confirmación: PASS.
- Reintento después de recargar: PASS.
- Prevención de duplicados: PASS.
- Nueva alerta independiente: PASS.

Prueba de regresión:
3 pruebas aprobadas, 0 errores.
Tiempo total: 5,558 segundos.

Estado: CORREGIDO Y VERIFICADO EN ENTORNO LOCAL.