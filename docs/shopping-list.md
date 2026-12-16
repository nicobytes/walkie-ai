# Lista de compras — walkie-ai (borrador)

Estado: **borrador pre-E05/E09**. Los modelos (E05/E06/E07), la ruta de audio
(E09) y el mapa de pines (E10) aún no están validados en la Pi; esta lista
separa lo imprescindible de lo provisional. Precios orientativos en USD/EUR,
confirmar en tienda local. La BOM definitiva será `hardware/BOM.md` tras E09.

## Fase 1 — Pi 5 por SSH (imprescindible para E05–E08)

| # | Componente | Cant. | Especificación / notas | Prioridad |
|---|---|---|---|---|
| 1 | Raspberry Pi 5 | 1 | **8 GB RAM** (no 4 GB: presupuesto de RAM de E05) | Obligatorio |
| 2 | Fuente USB-C oficial Pi 5 | 1 | 27 W, 5 V / 5 A (el proyecto pide 5V/5A) | Obligatorio |
| 3 | microSD | 1 | 32–64 GB, A2/Class 10 (o NVMe + HAT, ver opcional) | Obligatorio |
| 4 | Disipador / Active Cooler Pi 5 | 1 | Evita throttling en inferencia sostenida | Muy recomendable |
| 5 | Cable USB-C de datos | 1 | Para alimentar/configurar si hace falta | Recomendable |
| 6 | Ventilador/carcasa de pruebas | 1 | Abierta o stand; no hace falta carcasa final | Opcional |

> No hace falta pantalla: la Pi se usa por SSH (Wi-Fi integrado en Pi 5).
> Para el primer arranque puede servir un monitor/TV + mini-HDMI, o configurar
> Wi-Fi/SSH desde la imagen de Raspberry Pi OS.

## Fase 2 — Audio, botones y LED (E09 / E10)

Ruta A (preferida por hipótesis): HAT códec con un solo overlay.

| # | Componente | Cant. | Notas | Prioridad |
|---|---|---|---|---|
| 7 | ReSpeaker 2-Mic HAT (WM8960) **o** HAT WM8960 compatible con Pi 5 | 1 | Ruta A de E09; confirmar compatibilidad Pi 5/Bookworm | Decidir en E09 |
| 8 | Altavoz 4 Ω / 3 W (pequeño, para walkie) | 1 | Con conector JST o cables; comprobar impedancia con el HAT | Obligatorio audio |
| 9 | Espuma windscreen para micrófono | 1–2 | Micrófono a ≤ 5 cm de la boca | Recomendable |

Ruta B (fallback si el HAT no está disponible o cuesta >2×):

| # | Componente | Cant. | Notas | Prioridad |
|---|---|---|---|---|
| 10 | Micrófono USB compacto | 1 | Alternativa a la ruta A | Solo si E09 elige B |
| 11 | Amplificador MAX98357A (I2S) | 1 | + altavoz 4 Ω/3 W | Solo si E09 elige B |

Botones y LED (E10; pines de borrador en `config/app.yaml`):

| # | Componente | Cant. | Notas | Prioridad |
|---|---|---|---|---|
| 12 | Botón táctil / pulsador (momentáneo) | 4 | PTT, MODEL, LANG, RESET; idealmente con tapa/cap imprimible | Obligatorio |
| 13 | WS2812 / NeoPixel RGB | 1 | LED de estado (color por modelo/estado) | Obligatorio |
| 14 | Resistencia 330–470 Ω | 1–2 | Serie para datos del WS2812 | Obligatorio |
| 15 | Protoboard mini + cables dupont hembra/hembra y macho/hembra | 1 set | Prototipado sin soldar | Obligatorio |
| 16 | Cables, terminales o headers | varios | Soldadura según montaje final | Recomendable |

## Fase 3 — Portabilidad y carcasa (E09 / E11 / E12)

| # | Componente | Cant. | Notas | Prioridad |
|---|---|---|---|---|
| 17 | Batería USB-C PD 5 V/5 A (≥ 10 000 mAh) **o** UPS HAT + celdas 18650 | 1 | Objetivo ≥ 3 h en E09; confirmar que entrega 5V/5A | Recomendable |
| 18 | Tornillería M2.5 / M3 + separadores (standoffs) | set | Ensamblaje sin pegamento (E12) | Recomendable |
| 19 | Filamento PLA/PETG | 1 rollo | Carcasa impresa (E11/E12) | Solo con impresora 3D |
| 20 | Impresora 3D (o servicio de impresión) | — | Si no tienes: usar servicio de impresión bajo demanda para E11/E12 | Solo Fase 3 |

## Opciones / mejoras

| Componente | Notas |
|---|---|
| NVMe HAT + SSD M.2 2242/2230 (64–256 GB) | Mejor velocidad de carga de modelos y durabilidad que microSD (opcional; medir en E05) |
| Carcasa oficial Pi 5 / stand | Solo para proteger durante el desarrollo |
| Cable mini-HDMI + monitor | Solo para el primer arranque si no se preconfigura Wi-Fi/SSH |
| Fuente de banco USB-C con medidor | Útil para medir consumo en E09 (power_w) |

## Resumen de compra mínima para empezar Phase 1

1. Raspberry Pi 5 8 GB
2. Fuente oficial 27 W USB-C
3. microSD 32–64 GB A2
4. Active Cooler Pi 5

Con eso ya se pueden ejecutar E05–E08 por SSH. El resto (audio, botones, LED,
batería, carcasa) se compra/decide después de E09/E10 o en paralelo si quieres
adelantar Fase 2.

## Presupuesto orientativo (solo referencia)

| Bloque | Estimación |
|---|---|
| Pi 5 8 GB + fuente + microSD + cooler | ~$110–150 USD |
| Ruta A audio (HAT + altavoz + espuma) | ~$25–45 USD |
| Botones + LED + protoboard/cables | ~$10–20 USD |
| Batería / UPS portátil | ~$25–50 USD |
| Extras (NVMe HAT + SSD, tornillería, filamento) | ~$30–80 USD |

Los modelos (Gemma / Phi-4) son descargas, no compra física; ver
`deploy/install-pi.sh` para el plan de descarga.
