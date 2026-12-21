# Homework 3 · Ventanas de invierno

El [reto del módulo 3](https://datatalks.club/courses/production-ai-agents-generative-media/03-batch-media-generation-at-scale/homework) consistía en generar 200 ilustraciones y recuperar un trabajo interrumpido. Guardé **200 PNG completos**. El reemplazo dibujó los 86 pedidos pendientes y respetó los 14 archivos que ya estaban guardados.

| Pregunta | Respuesta | Cómo se obtuvo |
|---|---:|---|
| 1. Minutos transcurridos | **19.6735** | Desde la creación del primer trabajo hasta el resultado final, incluidas las esperas y revisiones |
| 2. Máximo de trabajos Spot simultáneos | **2** | Los intervalos de ejecución se solaparon durante 238,29 segundos |
| 3. Coste estimado en USD | **0.811332** | Tres trabajos con GPU y todas las llamadas de evaluación con consumo registrado |
| 4. Imágenes anteriores regeneradas | **0** | Ningún ID del primer control figura en los tiempos del reemplazo |

El [resumen de la ejecución](summary.json) registra `acceptance_rate_below_minimum`. Las imágenes ya estaban guardadas cuando la evaluación final se detuvo. El juez aprobó **7 de 19 pedidos evaluados** (36,84 %), devolvió 12 para revisión y dejó 181 sin evaluar. El mínimo era del 40 %.

| Inicial · k01 | Reemplazo · k17 | Segundo grupo · k158 |
|:---:|:---:|:---:|
| ![Telescopio bajo la aurora](samples/k01.png) | ![Tambor frente a una aldea nevada](samples/k17.png) | ![Helicóptero de juguete junto a una ventana](samples/k158.png) |
| Aprobada | Aprobada | Sin evaluar |

## Prueba de recuperación

| Trabajo | Estado | PNG válidos | Tiempo desde la creación |
|---|---|---:|---:|
| Primer grupo | Cancelado | 14 | 479,289 s |
| Reemplazo del primer grupo | Completado | 86 | 461,061 s |
| Segundo grupo | Completado | 100 | 471,483 s |

Comparé los [14 archivos antes y después](recovery.json). Coinciden sus huellas SHA-256 y sus fechas de modificación. Los tiempos de ilustración de [reemplazo](resume-latency.json) y [segundo grupo](second-latency.json) proceden de `steps.illustration.latency_s` en los archivos `metrics_batch.json` de los trabajadores. El reemplazo generó exactamente los ID de `k15` a `k100`.

Los 200 pedidos tienen **197 huellas distintas**. Tres pares recibieron el mismo prompt y produjeron archivos idénticos con la semilla fija de Sana. Son `k58` y `k138`, `k132` y `k172`, y `k136` y `k176`. Se pueden comprobar en el [registro de huellas](fingerprints.json). La pregunta 4 cuenta únicamente los ID ya guardados que volvió a dibujar el reemplazo.

## Coste estimado

- La suma de los tres intervalos desde la creación hasta la finalización fue de 1.411,832605 segundos. Para el trabajo cancelado utilicé la hora de cierre de la operación de cancelación. A 2,065 USD por hora de H100 Spot, la estimación es de **0,80984287 USD**.
- Los [19 veredictos finales](reviews.json) y las [cinco evaluaciones iniciales](initial-check.json) sumaron 8.646 tokens de entrada y 2.082 de salida. Con las [tarifas de Token Factory](https://tokenfactory.nebius.com/api/public/models_info) de 0,10 y 0,30 USD por millón, respectivamente, el coste fue de **0,0014892 USD**.
- El cálculo usa la tarifa Spot consultada al inicio. Excluye discos, almacenamiento y descuentos. La suma redondeada a seis decimales da **0,811332 USD**.

## Preparación

[Los 200 pedidos finales](final-orders.csv) conservan los ID, nombres, edades y listas de deseos del [CSV original](../../examples/mediafactory/data/kids.csv). Elegí el primer regalo de cada lista como protagonista de una escena de invierno. Para las categorías amplias elegí objetos concretos. Por ejemplo, un balón de baloncesto representa el material deportivo. En la [versión inicial](orders.csv) variaban el color de las cortinas, la madera de la plataforma y el paisaje.

[El generador de pedidos](../code/hw3_orders.py) añade `wish`, `greeting` y `prompt` y comprueba el CSV con `load_kids`. Cada trabajo ejecuta `--step text --step illustration` con Sana en una H100 Spot de `eu-north1`, con `--preemptible --follows-spot-price` y un máximo de 16 minutos.

## Límites y evaluación

- Reservé 2 USD y 40 minutos para la ejecución. El cálculo previo cubría tres trabajos de 16 minutos y 0,001 USD por posible revisión.
- Dividí los pedidos en dos grupos de 100 para compartir la carga del modelo. Solo permití dos trabajos simultáneos, dentro de la cuota de ocho máquinas Spot que mostraba Nebius al iniciar la ejecución.
- Fijé un mínimo acumulado del 40 % para los borradores. La [referencia del curso](../03-optimizing-cost.md) obtuvo 12 aprobados de 25. Con un primer control de cinco imágenes, exigir dos aprobadas permite cierta variación en esa muestra pequeña.
- El juez `google/gemma-3-27b-it` recibió una lista de requisitos para cada imagen mediante `review_picture`. El regalo debía verse claramente como motivo principal, sin texto legible, marcas de agua ni logotipos. Cada `RETRY` cuenta como revisión y conserva el PNG generado.
- El primer control de calidad se hace después de cancelar el trabajo inicial y antes de enviar el reemplazo y el segundo grupo. Los siguientes controles se hacen cada cinco revisiones de las imágenes ya guardadas.

## Interrupción y control de calidad

El programa pidió la cancelación al detectar siete imágenes. Mientras Nebius detenía el trabajo, el número aumentó a 14. Esperé a `CANCELLED` y verifiqué los archivos de `k01` a `k14` con Pillow. Cada archivo tenía un marcador de final de PNG válido. Las 100 tarjetas de texto del grupo inicial no influyen en este recuento.

Token Factory rechazó las peticiones que contenían dos mensajes de sistema. Usé `NativeOutput(Review)`, como en la [lección 4.3](../../04-evaluation-observability-production/code/judge_live.py), con el modelo y el esquema de evaluación del módulo 3. Esas peticiones rechazadas registraron cero tokens.

1. El [primer control](initial-check.json) paró la ejecución con 1 de 5 aprobadas. El juez había tratado indicaciones de estilo como requisitos. En la ilustración del telescopio, por ejemplo, exigió que la base fuera de roble.
2. Separé los requisitos obligatorios del texto artístico y evalué los mismos archivos. Con 5 de 14 aprobadas (35,7 %), el [segundo control](quality-stop.json) volvió a detener el lote. Conservé estos 14 veredictos.
3. Reanudé el trabajo con `--revise`. Para los 186 pedidos pendientes simplifiqué la escena y di más espacio al regalo. Mantuve el plazo, el presupuesto, los resultados previos y el umbral del 40 %. La evaluación acumulada se reanudó tras las primeras cinco revisiones de la nueva versión.

## Cómo comprobarlo

Desde la raíz del repositorio se pueden validar los pedidos y ejecutar las pruebas locales sin alquilar una GPU.

```bash
uv run python 03-batch-media-generation-at-scale/code/hw3_orders.py
uv run --extra dev pytest -q 03-batch-media-generation-at-scale/code/test_homework3.py
```

Para repetir la generación con coste, sigue la [configuración de Nebius](../README.md#run-from-your-own-nebius-account), comprueba la cuota, la tarifa y los límites, y elige un identificador nuevo. El programa utiliza `BUCKET` del entorno o del archivo local `.env` del módulo 2. El mismo identificador desde el mismo equipo permite reutilizar los recibos de los trabajos.

```bash
uv run python 03-batch-media-generation-at-scale/code/homework3.py --run-id hw3-winter-new
```

Si el primer grupo se detiene por calidad, el mismo comando con `--revise` aplica la segunda versión de los prompts a los pedidos pendientes. La carpeta local `code/runs/` guarda los recibos de la ejecución. Los resultados de la entrega se escriben en `homework/`.
