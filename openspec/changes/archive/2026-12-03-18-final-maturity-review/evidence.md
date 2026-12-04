# Repetición de controles de la evaluación final

La revisión de producto evaluada es [1c22a434](https://github.com/pedroluna-gh/preflightops/commit/1c22a43459cf6c0d7015beeba4a9746bb6a57a96).
El árbol `8be07672759bcf45c27c748ab424cf6f6ea1a01f` contiene 341 archivos y 80
subdirectorios. Se verificaron sus objetos al preparar una copia limpia y nuevamente
al terminar las pruebas. El mismo árbol pasó los [controles de CI](https://github.com/pedroluna-gh/preflightops/actions/runs/47238941752)
y [seguridad](https://github.com/pedroluna-gh/preflightops/actions/runs/47238941505) del PR #59.

| Control repetido en Windows, Python 3.12.13 | Resultado |
| --- | --- |
| Suite y cobertura con ramas | 1.296 pruebas aprobadas en 27,56 s y 87,71 % de cobertura |
| Ruff, mypy y OpenSpec | Formato y lint correctos, 41 módulos tipados y 13 especificaciones válidas en modo estricto |
| Sonda offline con 100 ejecuciones | 0 diferencias de replay, p50 0,2810 ms, p95 0,3193 ms, pico de memoria Python de 81.446 bytes |
| Distribución | Dos builds byte a byte idénticos, Twine, SBOM con 101 entradas e instalación limpia LOW/CRITICAL |
| Recuperación y compatibilidad | Dos entornos nuevos reprodujeron los mismos cuatro informes. Se validaron tres schemas por instalación. Repetir con un input faltante devolvió 2 y dejó el destino de reporte sin crear. |

## Reproducir la recuperación

1. Desde esa revisión, usar el entorno bloqueado y construir con `python scripts/release_build.py --output dist --epoch 1704067200`. Verificar la huella del wheel antes de instalarlo. El ensayo usó dependencias de runtime de la revisión con hashes y caché local.
2. En dos entornos nuevos, instalar las dependencias verificadas sin red y después el mismo wheel sin resolver dependencias. Ejecutar el CLI instalado desde fuera del árbol fuente.
3. En cada entorno, usar copias idénticas de `examples/services-low-risk.yaml` y `examples/change-low-risk.yaml`. Ejecutar el assessment con `--governance-at 2026-08-31T12:00:00Z`, `--output legacy.md`, `--json-output legacy.json` y `--telemetry-output operations.json`.
4. Ejecutar `preflightops report render` sobre `tests/fixtures/assessment/assessment-v1.golden.json` con `--json-output auditable.json` y `--markdown-output auditable.md`. Validar los documentos JSON con los schemas `risk-report-v1`, `operations-v1` y `assessment-report-v1`.
5. Comparar el nivel LOW y el identificador de assessment con sus fuentes. Comparar los bytes de los cuatro informes estables entre entornos. Los tiempos y la correlación de la telemetría son propios de cada ejecución.

| Artefacto | SHA-256 |
| --- | --- |
| Wheel de desarrollo | `c8c8547e32fe28e820ae4697e4a6d9aa57813ef75d5ea76d4657e6baad92e83d` |
| Distribución fuente | `234129021220112b956a1d9946efa885092fae53538bbd2cb72b466a6907b9be` |
| legacy.json | `884f076142f7af33a4c3b589610a037f909afe531c8048f43d887155c88735fc` |
| legacy.md | `9d203fe118529716b5dffc2bdd7dad113e94f945b1fec1a3d9cd7b2611191ff7` |
| auditable.json | `23793efeacab872fe3cabf4e47b98bc18fa574ab1433bee52522f229827ed96a` |
| auditable.md | `b333d89f0899e5a81c504dee0ee01da3952a84f94c61a0124e067d748dbc91c3` |

La recuperación demostrada abarca el CLI local, los artefactos identificados y los
inputs de prueba conservados. Quedan pendientes la aprobación de licencias para
publicación, la medición de campo y la revisión externa del uso que corresponda.

## Verificación posterior a la integración de la etapa 17

En el commit evaluado `1c22a43459cf6c0d7015beeba4a9746bb6a57a96` finalizaron correctamente
[CI](https://github.com/pedroluna-gh/preflightops/actions/runs/47241597453),
[Security](https://github.com/pedroluna-gh/preflightops/actions/runs/47241597376)
y [OpenSSF Scorecard](https://github.com/pedroluna-gh/preflightops/actions/runs/47241597339).
El control Required pasó. La revisión de dependencias estaba configurada para el PR y se
omitió en el evento push. Los cambios documentales, de schema y de pruebas quedaban fuera
de las rutas del flujo de fuzzing.
El [acta de cierre del PR #59](https://github.com/pedroluna-gh/preflightops/pull/59#issuecomment-7397855577) conserva la comprobación posterior a la fusión.
El [resultado de Scorecard](https://github.com/pedroluna-gh/preflightops/actions/runs/47241597339/job/144733920424)
registró cinco hallazgos. En esa muestra, 27 de 30 cambios tenían análisis estático de
seguridad y 0 de 25 tenían revisión aprobada.

## Integridad del expediente de la etapa 18

El [PR #60](https://github.com/pedroluna-gh/preflightops/pull/60) presentó el informe y cinco
archivos OpenSpec en `3e9b498156f567c8b5b8f4aca5819920d1edb28e`. Los seis objetos Markdown
coincidieron con la copia local por huella de objeto después de normalizar los saltos a LF.
La revisión incluye exclusivamente documentación del producto evaluado.

[CI del expediente](https://github.com/pedroluna-gh/preflightops/actions/runs/47242200003)
completó sus once trabajos, incluido Required. [Security del expediente](https://github.com/pedroluna-gh/preflightops/actions/runs/47242200243)
completó CodeQL y la revisión de dependencias. GitHub también registró el control de resultados
del análisis de código.

OpenSpec validó en modo estricto los 14 elementos del expediente activo. Después del archivo
pasaron las 14 especificaciones vigentes y el control de tareas archivadas de la etapa 18.
El archivo promueve la [especificación de evaluación de madurez](../../../specs/maturity-review/spec.md)
y conserva el [informe fechado](../../../../docs/FINAL_MATURITY_REVIEW.md). La publicación de
este archivo, los controles sobre su revisión final y la verificación del commit integrado
se registran por separado en el PR. Una actualización de este expediente requiere una revisión
documental que conserve la versión de producto y las fuentes originales.
