# Cierre de las interfaces de seguridad

[PR #83](https://github.com/pedroluna-gh/preflightops/pull/83) · [Revisión](https://github.com/pedroluna-gh/preflightops/commit/d4fd6d67c46f2a26d6f9e1fa86417373a3a2ef37) · [Fusión](https://github.com/pedroluna-gh/preflightops/commit/7189d8564bf44ff3c609d32091fcd353534dc1c7)

- El control de Windows identificó una escritura a través de un enlace simbólico colgante. La CLI ahora comprueba la entrada del directorio antes de la creación exclusiva. Mantener los directorios privados y sin escrituras concurrentes.
- Pasaron los 16 controles del PR, con 1.962 pruebas en Linux y cobertura del 88,87 %. [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/53298791282) · [Security](https://github.com/pedroluna-gh/preflightops/actions/runs/53298791277) · [Fuzzing](https://github.com/pedroluna-gh/preflightops/actions/runs/53298791371).
- Tras la fusión pasaron [CI](https://github.com/pedroluna-gh/preflightops/actions/runs/53300030984), [Security](https://github.com/pedroluna-gh/preflightops/actions/runs/53300030988), [Fuzzing](https://github.com/pedroluna-gh/preflightops/actions/runs/53300031027) y [Scorecard](https://github.com/pedroluna-gh/preflightops/actions/runs/53300030908).
- La rueda instalada en un entorno limpio reprodujo NO_FINDINGS, REVIEW y BLOCK. Omitir la entrada recupera el comportamiento operativo anterior. El importador no garantiza la autenticidad de las fuentes ni registra una decisión humana.
