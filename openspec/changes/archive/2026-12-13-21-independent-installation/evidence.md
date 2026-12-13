# Evidencia de instalación independiente

Se usó Python 3.12 en Windows, con dependencias resueltas por uv.lock. Se comparó el resultado histórico del productor 0.4.2 y el del candidato 0.5.0rc1. Cambiaron la versión y las huellas correspondientes.

- Pasaron 143 pruebas focalizadas y 1.617 en la suite, con cobertura de ramas del 88,25 %. Pasaron Ruff, mypy, OpenSpec estricto, la doble construcción reproducible, Twine, el SBOM del lock y el ensayo del paquete aislado.
- Se descargaron cuatro wheels binarios de runtime con hashes fijados. Se probó la instalación sin índice del conjunto de cinco wheels en otro entorno. Se verificaron las dependencias instaladas. Las pruebas también rechazan reemplazos del manifiesto, del candidato y de las dependencias.
- Se ensayó el cambio del entorno de la revisión anterior identificada como 0.4.2 al de 0.5.0rc1 y el retorno al primero. El ejemplo de bajo riesgo conservó LOW en los tres pasos. La compilación anterior usó el árbol de la etapa 20. El ensayo no representa una instalación desde una release publicada.
- El inventario cotejado con los metadatos de 94 distribuciones y seis wheels verificados cubre las 100 identidades externas del lock. Hay 222 avisos candidatos. El control de publicación rechazó el estado pendiente como se esperaba.

Se exige revisión humana de licencias y avisos antes de publicar. No se creó un tag ni se concedió una excepción. El kit requiere una fuente independiente de confianza para aprobar su huella. Para deshacer la integración se retira la invocación y se restaura conjuntamente el entorno, la política y el SHA anterior. La aceptación de dos equipos y el aislamiento de red de sus plataformas siguen pendientes de evidencia externa.

## CI y cierre

Pasaron los 16 controles del [PR 71](https://github.com/pedroluna-gh/preflightops/pull/71#issuecomment-7672248166). Se verificó el árbol completo de la revisión integrada `e096492df33fd3decdc23fcc32cdc77d319dfbf3` y los flujos posteriores en main.

[Security](https://github.com/pedroluna-gh/preflightops/actions/runs/49109423940) · [OpenSSF Scorecard](https://github.com/pedroluna-gh/preflightops/actions/runs/49109424064) · [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/49109424028) · [Fuzzing](https://github.com/pedroluna-gh/preflightops/actions/runs/49109423982)
