# Preparación de la observación

- Pasaron 135 pruebas dirigidas y 1.715 pruebas de la suite, con cobertura de ramas del 88,25 %. Ruff, mypy, OpenSpec estricto, construcción reproducible, Twine, SBOM y prueba de instalación aislada correctos.
- La ejecución doble de `python -m scripts.travel_demo` produjo el mismo resumen. La ruta explícita ausente devolvió 2. Un monitor ajeno dejó el riesgo en 80. Los dos controles propios lo situaron en 55. Con API saludable y una confirmación faltante se indicó detener la expansión y conciliar manualmente. Se verificó la evidencia firmada en memoria con claves de ensayo.
- La guía, el [repositorio de ejemplo](https://github.com/pedroluna-gh/preflightops-demo/pull/2) y los [ejemplos web propuestos](https://github.com/pedroluna-gh/preflightops/pull/72) fijan el evaluador `e096492df33fd3decdc23fcc32cdc77d319dfbf3`. El [trabajo de lectura](https://github.com/pedroluna-gh/preflightops-demo/actions/runs/49110010047) y el [ensayo manual](https://github.com/pedroluna-gh/preflightops-demo/actions/runs/49110091751) pasaron en un repositorio separado. La prueba local de los mismos archivos produjo HIGH 75 y REVIEW.

La prueba sintética no cuenta como participación externa. Faltan aprobación de licencias, firmas independientes reales, consentimiento, muestra y seguimiento. Se conserva la revisión humana. Ante pérdida de confianza, detener admisiones, retirar la integración, volver a la ficha de revisión previa y ejecutar las bajas autorizadas. No se abrió una cohorte ni se activó publicación externa de datos operativos.

## CI y cierre

Pasaron los 15 controles sobre la implementación del [PR 73](https://github.com/pedroluna-gh/preflightops/pull/73/checks) en `62513bd59c1802c6792766189a8ae703161f5fc2` antes del archivo de la especificación. [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/49110248627) · [Seguridad](https://github.com/pedroluna-gh/preflightops/actions/runs/49110248502). El PR exige volver a validar el árbol final.
