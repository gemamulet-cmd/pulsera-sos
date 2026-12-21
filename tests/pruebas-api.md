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
| API-006 | Persistencia tras reiniciar | Pendiente de confirmación |

## Observaciones

Se registró correctamente una alerta del
dispositivo pulsera-demo-001 con ID 1.

El sistema rechaza solicitudes sin dispositivo.

Las pruebas corresponden al entorno local.
El envío real de notificaciones aún no está implementado.