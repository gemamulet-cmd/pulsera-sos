# Pulsera SOS

## Cosmo Hacks 2026

Prototipo de un dispositivo portátil de asistencia y
alerta para adultos mayores.

## Problema

Los adultos mayores que viven solos pueden experimentar
situaciones de emergencia y tener dificultades para
comunicarse con sus familiares.

El proyecto nace de una necesidad familiar real en
San Juan, Argentina.

## Objetivo

Desarrollar una pulsera con un botón SOS que permita
solicitar ayuda a través de una aplicación móvil.

## Tecnologías

- ESP32
- C++ / Arduino
- Wokwi
- GitHub
- Bluetooth (integración prevista)

## Estado actual

- Botón SOS funcional en simulación.
- Confirmación visual mediante LED.
- Apagado automático del LED después de 3 segundos.

La comunicación móvil y las alertas remotas están
pendientes de desarrollo.

El prototipo web de Abrazo SOS incorpora autenticación de familiares y
credenciales independientes por dispositivo (SEC-01). Antes de iniciar el backend,
consultar la [configuración local aislada, permisos y límites](docs/SEC-01.md).
Los [resultados de seguridad y regresión](tests/pruebas-seguridad.md) documentan
la verificación con bases temporales.

La comprobación inicial de conexión tiene un límite de 3 segundos y permite
activar o recuperar SOS sin esperar su respuesta. Cada intento de registro
dispone de 10 segundos; si no se confirma, conserva el pendiente para reintentar.
Ver [corrección P1 y evidencia](tests/defecto-salud-inicial.md).

## Simulación

https://wokwi.com/projects/483970294835044353

## Uso de inteligencia artificial

Se utiliza ChatGPT como asistente de aprendizaje,
orientación técnica, generación y explicación de código,
resolución de errores y documentación.

## Limitaciones

Este proyecto es un prototipo experimental y todavía
no constituye un sistema de emergencias validado.

## Desarrolladora

Gema Mulet — Estudiante de Desarrollo de Software.
San Juan, Argentina.
