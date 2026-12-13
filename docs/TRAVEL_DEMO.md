# Ensayo local de una reserva ficticia

Desde la raíz de la copia revisada, con PreflightOps y sus dependencias de ejecución
ya instalados, ejecutá dos veces el mismo comando.

```sh
python -m scripts.travel_demo
```

No se necesitan cuentas, infraestructura, Terraform ni conexión de red. El ejemplo
lee sólo los [archivos sintéticos](../examples/travel-demo/) y emite un resumen JSON.
Un código 0 indica que el ensayo llegó hasta la verificación. La decisión sobre
la expansión se lee en `business_review.expansion`. El ensayo nunca despliega,
escribe en tickets, concede aprobación ni ingresa observaciones al piloto.

## De la infraestructura al resultado de negocio

1. **Plan ausente.** La CLI recibe una ruta explícita inexistente en una carpeta
   temporal. Debe devolver 2 y dejar el informe sin crear. El siguiente caso
   independiente usa el [plan disponible](../examples/travel-demo/plan.json).
2. **Alcance del monitoreo.** Con la política `travel`, sustituir la señal de
   confirmaciones por una de nómina deja un solo monitor pertinente. El control
   falla y el riesgo es 80. Con las dos referencias del servicio se obtiene
   `pass` para monitoreo y riesgo MEDIUM 55 por exposición a producción y criticidad.
3. **Resultado operativo.** Los criterios siguientes pertenecen a esta demostración.
   Se aplican sobre [mediciones ficticias](../examples/travel-demo/signals.yaml)
   sin modificar la puntuación del motor.

| Recorrido | Observación inicial | Recomendación |
| --- | --- | --- |
| Disponibilidad regional | En el sur el p95 es 430 ms. Cada región requiere como máximo 250 ms y al menos 99,90 % de disponibilidad, expresada en puntos básicos. | Detener la expansión en el sur y verificar la ruta afectada por separado. |
| Confirmación | La API devuelve 200. Se aceptaron diez reservas y sólo hay nueve confirmaciones. | Detener la expansión. Una persona debe conciliar las reservas pendientes con las confirmaciones y descartar duplicados antes de reintentar. El recuento agregado por sí solo no demuestra correspondencia individual. |
| Anillos | El primer anillo acumuló 15 minutos saludables y el segundo sólo ocho. | Mantener el segundo anillo. Cada anillo necesita salud, al menos 15 minutos observados, responsable y recuperación definida. Ante degradación, el responsable evalúa volver a la versión anterior. |

Para comprobar las condiciones en una copia de ensayo, cambiá el p95 del sur a
250, las confirmaciones a 10 y los minutos del segundo anillo a 15. Volvé a
ejecutar. Con las tres condiciones resueltas y la recomendación técnica compatible,
se obtiene `OWNER_REVIEW`. La aprobación sigue siendo humana. Los valores son
criterios didácticos y requieren calibración antes de considerar cualquier uso real.

## Evidencia y retirada

Con la misma versión, entradas y contexto fijo, comprobá que coincidan
`assessment_id`, `business_review_sha256` y el resto del resumen. El ID identifica
la evaluación técnica. El segundo digest identifica la recomendación del ejemplo.
Una clave Ed25519 efímera firma en memoria la evidencia v2 vinculada al contrato,
al cambio y a los hashes de catálogo, inventario, plan, mediciones y recomendación.
Se verifican la firma, la política, la identidad del cambio, la vigencia con reloj
fijo y las entradas. La clave cambia en cada ensayo y carece de autoridad externa.

Un fallo de verificación interrumpe el ensayo con código 2. Para retirarlo,
dejá de ejecutar el comando y descartá las copias sintéticas. Los resultados
quedan fuera de las métricas de adopción y precisión.
