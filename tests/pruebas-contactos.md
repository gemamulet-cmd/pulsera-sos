# Pruebas funcionales - Contactos

Fecha: 21/12/2026

| ID | Prueba | Resultado |
|---|---|---|
| CT-001 | Registro de contacto mediante API | PASS |
| CT-002 | Registro mediante interfaz web | PASS |
| CT-003 | Listado de contactos | PASS |
| CT-004 | Rechazo de teléfono duplicado | PASS |
| CT-005 | Rechazo de teléfono inválido | PASS |
| CT-006 | Validación de campos obligatorios en interfaz | PASS |

## Observaciones

Se registraron dos contactos de prueba.

El sistema rechazó teléfonos duplicados,
teléfonos con formato inválido y formularios vacíos.

## Limitaciones

- Sin autenticación ni control de acceso.
- Datos exclusivamente de prueba.
- Sin edición o eliminación de contactos.
- Sin envío real de notificaciones.