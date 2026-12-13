# Evidencia local de cobertura de evaluación

Candidato de la etapa 19 sobre `1d358d19a9bfa5d2dc6fd16098a7d1281b41c5b7`. Pruebas con ejemplos sintéticos, Python 3.12 y el entorno verificado por `uv sync --locked --all-extras --group quality --check`. Sin sistemas externos de operaciones.

- Pasaron 228 pruebas focalizadas. Se ejecutó el paso Bash real con CLI local, lectura simulada de metadatos y sin credenciales.
- Pasaron 1.414 pruebas con 87,90 % de cobertura del paquete, incluido el seguimiento de ramas. Ruff en formato y lint, mypy, validación de excepciones y OpenSpec estricto en verde.
- Dos construcciones idénticas, metadatos de wheel y sdist válidos con Twine, inventario completo de dependencias y prueba de instalación limpia repetida sin red. La revisión para publicar una versión sigue pendiente.
- Con la política de viajes, un monitor propio da 80 puntos. El monitor ajeno conserva 80. Dos propios referenciados dan 55. Dos referencias ausentes conservan ambos hallazgos y se obtiene un veredicto indeterminado.
- Las entradas de análisis explícitamente ausentes detienen la Action incluso con umbral desactivado. Dos planes candidatos sin selección dejan vacía la lista de planes evaluados.

En una verificación adicional, una política que necesita monitoreo produjo riesgo bajo con cobertura indeterminada. La recomendación, el resumen y el registro técnico ahora piden detenerse. El umbral activo impide el pase y el modo de observación informa explícitamente la ausencia de cobertura. Las seis combinaciones de archivo presente y ausente de la auditoría dieron salida 1 con hallazgos críticos y salida 2 sin informe cuando faltó la entrada solicitada.

La CI del PR debe corroborar el candidato, incluidas otras plataformas. El alcance inferido y las referencias sin atributos explícitos requieren confirmación del responsable. Para revertir, restaurar la revisión anterior y cotejar manualmente los vínculos de monitores y la presencia de entradas. La precisión en cambios reales sigue sin estimación.

## CI y cierre

Pasaron los 15 controles del [PR 69](https://github.com/pedroluna-gh/preflightops/pull/69#issuecomment-7671706524). Se verificó el árbol completo de la revisión integrada `829c696ba277b72a24170330076605112b90c5fc` y los flujos posteriores en main.

[OpenSSF Scorecard](https://github.com/pedroluna-gh/preflightops/actions/runs/49105810451) · [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/49105810482) · [Security](https://github.com/pedroluna-gh/preflightops/actions/runs/49105810450) · [Fuzzing](https://github.com/pedroluna-gh/preflightops/actions/runs/49105810538)
