# security-evidence

## Purpose

Separar los hallazgos de seguridad, la completitud de los reportes y el riesgo operativo sin exponer información sensible.

## Requirements

### Requirement: Ingesta local explícita

El núcleo SHALL admitir reportes existentes de CodeQL, Dependabot, Trivy, Gitleaks y SARIF 2.1.0 sin hacer llamadas de red.

#### Scenario: Productores exitosos

- **WHEN** se entregan fuentes completas y válidas
- **THEN** el resumen contiene conteos estables por fuente y severidad, riesgo de seguridad y confianza independientes

#### Scenario: Fallo o exportación parcial

- **WHEN** un productor falla, se omite un reporte solicitado o hay evidencia inválida o incompleta
- **THEN** la fuente queda en UNKNOWN y nunca genera una recomendación limpia

#### Scenario: Crítico con evidencia incompleta

- **WHEN** otra fuente válida contiene un crítico
- **THEN** se conserva el crítico y la recomendación de bloqueo sin aprobar ni rechazar el cambio humano

### Requirement: Privacidad de los reportes

El importador MUST limitar entradas y descartar contenido libre sin alterar los contratos previos.

#### Scenario: Reporte hostil

- **WHEN** un informe contiene texto sensible, una ruta insegura o claves duplicadas
- **THEN** no se divulga el contenido y se rechazan las entradas ambiguas o fuera del ámbito permitido
