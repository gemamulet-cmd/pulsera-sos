# Pruebas funcionales - Simulador Pulsera SOS

Fecha: 21/12/2026
Entorno: Windows, Python, Flask y SQLite.
Modalidad: Pruebas manuales en entorno local.

| ID | Caso de prueba | Resultado |
|---|---|---|
| SIM-01 | Activación SOS desde el simulador | OK |
| SIM-02 | Visualización en el panel familiar | OK |
| SIM-03 | Detección de servidor desconectado | OK |
| SIM-04 | Recuperación de la conexión | OK |
| SIM-05 | Reenvío de un evento sin duplicar registros | OK |
| SIM-06 | Registro de eventos diferentes | OK |
| SIM-07 | Generación automática de UUID | OK |
| SIM-08 | Almacenamiento local y reintentos automáticos | OK |
| SIM-09 | Recuperación después de cerrar el simulador | OK |
| SIM-10 | Simulación de confirmación perdida | OK |

## Limitaciones

- Comunicación Bluetooth y ubicación simuladas.
- No existe integración con hardware físico.
- No se envían notificaciones reales.
- Sin autenticación de dispositivos ni familiares.
- La fecha del servidor corresponde a la recepción.
- Pruebas de concurrencia pendientes.
- Sin validación para uso en emergencias reales.

## Conclusión

El prototipo permite registrar alertas, conservar solicitudes
pendientes ante desconexiones y recuperar eventos sin duplicar
registros en los escenarios probados.