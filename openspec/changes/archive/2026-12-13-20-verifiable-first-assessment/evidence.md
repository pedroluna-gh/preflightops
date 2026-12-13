# Evidencia de la primera evaluación verificable

Se probó en una copia del árbol remoto con los cambios de esta etapa y el cierre de la anterior. Se excluyeron las ediciones locales ajenas al cambio. Python 3.12, dependencias del lock y Bash local.

- Pruebas directas de CLI, interfaz local, paso de la Action, guía de tres trabajos, contexto, vinculación, entrega y medición. Pasaron 246.
- Suite completa con cobertura de ramas, 1.562 pruebas y 88,25 %. Umbral del proyecto 85 %.
- Ruff, mypy, registro de excepciones, seguimiento de licencias y OpenSpec estricto. La revisión humana de licencias sigue pendiente.
- Doble construcción de wheel y sdist, Twine, SBOM del lock y prueba de instalación aislada desde la caché local.

El mismo caso y contexto conservaron los bytes. La omisión de alcance y los estados ERROR o UNKNOWN impidieron confiar en una señal positiva. En el ejemplo de producción con controles completos se preservó el riesgo 45 y se retiró la alerta de corrección. La interfaz de observación sólo conservó la señal y las categorías autorizadas.

El intercambio de documentos del mismo servicio, una presentación distinta o la alteración del destino impidieron publicar. Se usaron claves Ed25519 temporales y transporte simulado. Un reintento secuencial de la misma propiedad no generó otra escritura. El comportamiento de gateways, concurrencia y consistencia remota sigue sin validación externa.

Para revertir, retirar las opciones nuevas, desactivar el publicador y volver a la revisión aprobada anterior. Preservar la primera presentación, el consentimiento y los plazos de retirada. Conciliar por separado cualquier entrega incierta. La evidencia técnica no concede aprobación de cambios ni acredita eficacia en uso real.

## CI y cierre

Pasaron los 15 controles del [PR 70](https://github.com/pedroluna-gh/preflightops/pull/70#issuecomment-7672030516). Se verificó el árbol completo de la revisión integrada `c98cf1cb2b00d350c79056d435be39ee7c01c0f0` y los flujos posteriores en main.

[OpenSSF Scorecard](https://github.com/pedroluna-gh/preflightops/actions/runs/49107989965) · [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/49107990075) · [Security](https://github.com/pedroluna-gh/preflightops/actions/runs/49107990046) · [Fuzzing](https://github.com/pedroluna-gh/preflightops/actions/runs/49107989998)
