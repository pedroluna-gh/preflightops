# Preparación privada de la observación

**Estado inicial** · No se ha iniciado una observación ni se ha acreditado
adopción. Las pruebas usan datos inventados y claves efímeras. El verificador
local sólo prepara la revisión humana. Carece de funciones para firmar,
admitir participantes, abrir el registro, ejecutar cambios o enviar datos.

## Antes de evaluar un equipo

1. Acordar por escrito **un equipo y entre uno y tres servicios**. Delimitar
   repositorios, revisión de origen, versión, política, elegibilidad y umbrales
   del [piloto](PILOT_RUNBOOK.md). Asignar responsable, custodio y una persona
   revisora ajena a la autoría, operación y decisión de admisión. Documentar
   quién puede detener el piloto y cuándo se eliminan los registros.
2. Obtener consentimiento específico y previo de todas las personas afectadas.
   Separar el permiso de observación del permiso para medir uso voluntario.
   Explicar finalidad, plazo, acceso y canal privado de retirada. Conservar
   autorizaciones y correspondencias bajo custodia, fuera del código.
3. Ensayar el retorno al flujo manual con un caso ficticio. Confirmar que
   la primera recomendación permanece oculta hasta el juicio humano, que
   existe una referencia independiente y que el soporte puede detener el uso.
4. Solicitar las dos firmas externas del protocolo. Una autoridad competente
   y una persona revisora independiente deben usar claves Ed25519 diferentes.
   El responsable de confianza valida sus identidades, facultades, conflictos,
   origen y revocaciones fuera de la herramienta. Dos claves distintas por
   sí solas no demuestran independencia.
5. Recibir una instantánea de confianza vigente. Obtener su SHA-256 de un
   control autenticado independiente del expediente recibido. No calcular el
   valor esperado a partir del archivo entregado por quien propone el piloto.
   Verificar la hora UTC del equipo y consultar retiradas antes de cada uso.

## Verificación local

Usar la revisión aprobada del proyecto en un entorno de revisión con
`cryptography` y `jsonschema` (extra `test`). Preparar una carpeta local privada
fuera del repositorio, sin enlaces ni unidades de red. En POSIX usar modo
`0700` para la carpeta y `0600` para archivos. En Windows restringir las ACL
al custodio. Cada archivo se limita a 256 KiB. Evitar capturas de pantalla,
logs compartidos y artefactos de CI con datos reales.

```bash
python -I scripts/observation_readiness.py verify \
  --protocol "$PRIVATE/protocol.json" --trust "$PRIVATE/trust.json" \
  --trust-sha256 "$TRUSTED_PIN"
```

El código 0 y `human_review_only` permiten presentar el expediente a revisión.
**No habilitan la recogida**. La decisión de admisión tiene que quedar en un
acto humano independiente y anterior a cada primer uso. El código 2 exige
pausar y revisar las entradas en privado. Ante ausencia de confirmación
actual de revocaciones, detener el proceso incluso si la instantánea aún
no venció. El verificador trabaja sin red y no puede detectar una retirada
posterior a su emisión.

### Formato para el custodio y los firmantes

Los campos enumerados son obligatorios. Se rechazan extras, claves repetidas,
marcas horarias sin UTC y firmas inválidas. Usar UTC con segundos completos
en formato `YYYY-MM-DDTHH:MM:SSZ`. Los identificadores de origen, equipo,
grupo, servicio y cambio deben ser alias aleatorios de 32 bytes en hexadecimal
minúsculo. Conservar sólo en privado la asociación del origen con la revisión
y el catálogo autorizados. Usar identificadores estables del cambio lógico,
incluidos los reintentos. No insertar nombres, tickets, rutas, URL ni secretos.

La instantánea `trust.json` contiene los siguientes campos.

| Campo | Contenido controlado por la autoridad de confianza |
| --- | --- |
| `schema`, `state` | `observation-trust-v1`, `active` |
| `origin`, `kind` | Origen autorizado y una sola categoría, `synthetic` o `voluntary` |
| `version`, `policy_sha256` | Versión exacta del evaluador local y SHA-256 de la política congelada |
| `authority_key`, `reviewer_key` | Claves públicas Ed25519 independientes, 32 bytes en hexadecimal minúsculo |
| `checked_at`, `expires_at` | Control de vigencia y revocación, con vencimiento exclusivo y duración máxima de 24 horas |
| `teams` | Lista de 1 a 25 ámbitos con `team`, `group`, `services`, `consent_sha256`, `protocol_sha256` y `state` |

Cada ámbito debe estar `active`. Un grupo representa una unidad de decisión
independiente. Dos equipos que comparten responsable cuentan como un solo
grupo y no pueden ocupar dos lugares. `services` contiene de uno a tres
alias únicos ordenados. `consent_sha256` referencia la constancia privada de
consentimiento completo. `protocol_sha256` cubre el contenido canónico firmado
del protocolo. El pin de confianza cubre los **bytes exactos** de `trust.json`.

El protocolo y la cohorte usan el mismo sobre JSON de tres campos.
`payload` contiene el objeto firmado. `authority_signature` y
`reviewer_signature` son firmas Ed25519 independientes del mismo objeto,
de 64 bytes cada una en hexadecimal minúsculo. Para firmar externamente,
serializar sólo `payload` como JSON compacto con claves ordenadas, sin salto
final ni valores no finitos. La referencia exacta es
`json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()`.
No delegar claves privadas en el verificador.

El contenido de cada protocolo incluye `schema` igual a
`observation-protocol-v1`, `origin`, `kind`, `version`, `policy_sha256`,
`team`, `services`, `consent_sha256`, `consented_at`, `signed_at`,
`valid_from`, `valid_until` y `controls`. El consentimiento precede a las
firmas o coincide con ellas. La verificación externa de estado sucede tras
la firma. El período de vigencia incluye el inicio y excluye el vencimiento.

Los firmantes confirman explícitamente este conjunto de controles.

```json
{
  "mode": "shadow",
  "first_signal": "sealed_until_human_label",
  "external_writes": "disabled",
  "decisions": "human_only",
  "scope_review": "independent",
  "consent": "all_before_use",
  "support": "available",
  "reference": "available",
  "rollback": "rehearsed",
  "pause_on": [
    "withdrawal", "revocation", "scope_or_policy_drift",
    "privacy_or_blinding_failure", "critical_miss",
    "threshold_or_coverage_breach", "stop_request"
  ]
}
```

## Uso voluntario y retorno

Sólo después de una admisión externa y con permiso de medición, revisar
una cohorte cerrada por el custodio y firmada por ambas autoridades.

```bash
python -I scripts/observation_readiness.py measure \
  --cohort "$PRIVATE/cohort.json" --trust "$PRIVATE/trust.json" \
  --trust-sha256 "$TRUSTED_PIN"
```

El contenido de la cohorte incluye `schema` igual a `voluntary-activation-v1`,
`origin`, `kind`, `as_of` y `teams`. Consignar la fecha de corte real y una
fila por cada equipo del conjunto previamente acordado, sin excluir intentos
fallidos. No mezclar simulaciones y observaciones. Cada fila contiene los
siguientes datos.

- `protocol` contiene el sobre completo del equipo con las dos firmas.
- `admitted_at` documenta la admisión humana previa. `started_at` registra
  cuándo el equipo aceptó comenzar la instalación y evaluación por sí mismo.
- `first` es la primera evaluación técnica válida de un cambio propio,
  expresada como objeto con `change` y `at`, o `null` si no se completó.
  El tiempo incluye configuración inicial y correcciones. No reiniciar el
  cronómetro tras un error ni exigir que el riesgo sea bajo.
- `returns` contiene hasta 100 usos posteriores con los mismos dos campos.
  Incluir reintentos con el alias original para evitar contar un nuevo uso.
- `tracked_until` es el último instante hasta el cual existe cobertura
  comprobada. Debe ser anterior o igual al corte y al reloj de verificación.

La activación rápida exige **menos de 15 minutos** sobre todos los equipos
que comenzaron. El retorno exige una evaluación posterior de **otro cambio
dentro de 14 días**, incluido el límite, desde la primera evaluación. Su
denominador sólo incluye seguimientos con los 14 días completos. Se informan
por separado los períodos abiertos, la cobertura perdida y los equipos sin
primera evaluación. El objetivo conjunto exige que **dos grupos independientes**
cumplan ambas condiciones. Un resultado sintético nunca acredita el objetivo.
La salida es privada incluso sin identificadores. No publicar celdas pequeñas.
Estos indicadores no miden precisión, reducción de incidentes ni disponibilidad.

## Ampliación y retirada

| Repositorios | Condición para proponer la siguiente revisión |
| --- | --- |
| 1 | Un equipo ensaya la lectura mínima, la separación de la señal y la retirada. Resolver problemas de permisos y probar la vuelta al flujo humano. |
| 5 | Revisar la selección y las autorizaciones por repositorio. Medir dos grupos independientes, contrastar sus devoluciones y cerrar los seguimientos. |
| 25 | Sólo con nueva revisión del alcance, privacidad, capacidad de soporte y controles operativos. Ampliar por lotes con responsables y salida ensayada. |

La cantidad de repositorios nunca sustituye la cantidad de equipos. Cada
ampliación requiere decisión humana, nueva referencia de origen y protocolo
actualizado. Ante cualquiera de las siete causas de pausa, suspender
admisiones y publicaciones, volver a la revisión manual, retirar la confianza
afectada y ejecutar las bajas y eliminaciones acordadas. Reanudar únicamente
con corrección verificada, nuevo ensayo de retorno y autorización renovada.
