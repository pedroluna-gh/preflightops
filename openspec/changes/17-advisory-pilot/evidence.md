# Verificación del protocolo de piloto

La revisión de base es `e10090dbfb33cf541b6b18aa0a381e8ba7ea3c47`. El cambio entrega
la carta del piloto, el plan de instrumentación, la especificación del tablero y el
checklist de decisión en `docs/PILOT_RUNBOOK.md`. El contrato de datos está en
`schemas/pilot-observation-v1.schema.json` y la plantilla de cierre en
`docs/PILOT_REVIEW_TEMPLATE.md`. Los ejemplos de prueba son sintéticos.

## Resultados locales

| Control | Resultado |
| --- | --- |
| Conformidad del contrato | 36 pruebas nuevas. Se verificaron la estructura cerrada, la privacidad y las combinaciones válidas entre línea base, observación, señal y resultado. |
| Suite en Windows, Python 3.12.13 | 1.296 pruebas aprobadas en 24,34 s y 87,71 % de cobertura con ramas |
| Calidad | Ruff en 106 archivos y mypy en 41 módulos |
| OpenSpec | 13 elementos válidos en modo estricto, incluidos la propuesta y sus escenarios |
| Procedimiento publicado | El ejemplo de validación local devolvió 0 con una fila válida, 1 con una fila rechazada y 2 con un extracto vacío. Los enlaces entre guía, schema y plantilla resuelven. |
| Distribución | Dos builds idénticos, validación Twine e instalación local limpia con escenarios LOW y CRITICAL |

SHA-256 del wheel de desarrollo: `c8c8547e32fe28e820ae4697e4a6d9aa57813ef75d5ea76d4657e6baad92e83d`.
SHA-256 de la distribución fuente: `234129021220112b956a1d9946efa885092fae53538bbd2cb72b466a6907b9be`.
El schema del piloto se consume desde el repositorio. El paquete ejecutable conserva el mismo wheel que la etapa anterior.

## Alcance y reversión

Faltan participantes, etiquetas humanas de referencia y resultados observados. La falta de
estos datos impide estimar precisión, ahorro, satisfacción y preparación para bloqueo.
El custodio puede detener el piloto, retirar la señal del proceso y aplicar la retención
consentida. Para revertir los materiales del proyecto, conservar la revisión del protocolo
asociada a los datos ya recogidos y revertir el PR por separado de las actualizaciones
de seguridad y resiliencia.
