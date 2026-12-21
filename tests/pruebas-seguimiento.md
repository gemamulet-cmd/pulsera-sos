# Pruebas de seguimiento de emergencias

Fecha: 21/12/2026
Entorno: servidor Flask local y SQLite.
Dispositivo: pulsera-demo-001.
Datos: simulados.

| ID | Caso de prueba | Resultado |
|---|---|---|
| SEG-01 | Migración sin pérdida de alertas | OK |
| SEG-02 | Asignación del primer responsable | OK |
| SEG-03 | Rechazo de un segundo responsable | OK |
| SEG-04 | Conservación del responsable original | OK |
| SEG-05 | Asignación desde el panel familiar | OK |
| SEG-06 | Registro de ubicación simulada | OK |
| SEG-07 | Apertura de coordenadas en Google Maps | OK |
| SEG-08 | Rechazo de cambios por otro contacto | OK |
| SEG-09 | Cambio de estado a en camino | OK |
| SEG-10 | Confirmación y resolución de alerta | OK |
| SEG-11 | Persistencia del estado resuelto | OK |
| SEG-12 | Ciclo completo con ubicación simulada | OK |
| SEG-13 | Colores de estados pendiente, atención y resuelto | OK |
| SEG-14 | Ordenamiento por prioridad | OK |
| SEG-15 | Registro de alerta sin ubicación | OK |
| SEG-16 | Registro con coordenadas inválidas y advertencia | OK |

## Limitaciones

- La ubicación es simulada.
- Los familiares se seleccionan en modo demo.
- No existe autenticación real.
- No se envían notificaciones reales.
- No se ha integrado todavía el dispositivo físico.
- Falta probar la concurrencia real de solicitudes.
- No es un sistema de emergencias validado.