
# Pruebas funcionales - Pulsera SOS

Fecha: 20/12/2026
Tester: Gema Mulet
Entorno: Simulador Wokwi
Versión del prototipo: 0.1

## Casos de prueba

| ID | Prueba | Resultado esperado | Estado |
|---|---|---|---|
| TC-001 | Iniciar ESP32 | Mensaje de inicio | PASS |
| TC-002 | Presionar botón | Mensaje SOS ACTIVADO | PASS |
| TC-003 | Mantener botón presionado | Una sola alerta | PASS |
| TC-004 | Soltar botón | No generar otra alerta | PASS |
| TC-005 | Presionar nuevamente | Generar nueva alerta | PASS |
| TC-006 | Activar SOS | Encender LED rojo | PASS |
| TC-007 | Esperar 3 segundos | Apagar LED automáticamente | PASS |
| TC-008 | Reactivar LED después del apagado | Encender nuevamente | PENDIENTE |

## Incidencias solucionadas

- Generación repetida de mensajes SOS.
- Polaridad invertida del LED.
- Error de sintaxis en diagram.json.

## Pruebas futuras

- Rebote físico del pulsador.
- Conexión Bluetooth.
- Comunicación con aplicación móvil.
- Recepción de alertas por familiares.
- Autonomía de batería.
- Pérdida de conexión.

## Observaciones

Las pruebas fueron realizadas en simulación.
El LED confirma la activación local del botón, no
la recepción de una alerta por parte de un familiar.
