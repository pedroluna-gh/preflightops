## ADDED Requirements

### Requirement: Disponibilidad de la versión exacta

El monitor SHALL consultar la versión exacta de Pillow en PyPI usando un runner hospedado y SHALL conservar los controles obligatorios de PreflightOps.

#### Scenario: Versión publicada

- **WHEN** PyPI contiene un artefacto no retirado y válido de Pillow 13.1.0
- **THEN** la ejecución registra AVAILABLE sin aprobar ni desplegar el producto

#### Scenario: Versión ausente o retirada

- **WHEN** PyPI responde con un catálogo válido sin la versión exacta o todos sus archivos están retirados
- **THEN** el resultado distingue la espera de una retirada

#### Scenario: Respuesta no confiable

- **WHEN** hay un fallo de red, una respuesta incoherente o una versión con artefactos inválidos
- **THEN** la ejecución falla con UNKNOWN sin divulgar la respuesta

### Requirement: Independencia y privilegios

El monitor MUST funcionar sin laptop ni secretos de usuario.

#### Scenario: Comprobación en un PR

- **WHEN** se comprueba el monitor en un PR
- **THEN** no se conceden permisos de escritura ni se alteran ramas, dependencias o releases
