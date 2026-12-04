## MODIFIED Requirements

### Requirement: Lifecycle controlado
Providers SHALL declarar capabilities read-only, recibir credenciales inyectadas y
respetar cancelación cooperativa y deadlines; respuestas tardías MUST fallar cerrado.
El presupuesto SHALL incluir la espera por el runner ocupado. Un timeout de espera
MUST NOT abrir/cerrar el provider de otra ejecución ni consultar credenciales.

#### Scenario: Cancelación previa
- **WHEN** una solicitud está cancelada antes de iniciar
- **THEN** no se consultan credenciales ni se invoca la recolección

#### Scenario: Saturación concurrente
- **WHEN** otra ejecución ocupa el runner más allá del presupuesto de espera
- **THEN** la solicitud devuelve ERROR/TIMEOUT y la ejecución activa conserva su lifecycle

#### Scenario: Fallos repetidos
- **WHEN** timeout, rate limit, auth expiry, respuesta corrupta, parcialidad u outage se repiten
- **THEN** no entran en caché como PASS y la telemetría registra degradación sin mensajes remotos
