# Handoff — Prototipo Mac completo, siguiente: Raspberry Pi 5 (Phase 1)

_Actualizado 2026-12-16. Estado del repo al comprar la Raspberry Pi._

## Resumen en una línea

El **prototipo funcional ya corre en Mac**: **Gemma 4 E2B** (`litert_http` vía
`litert-lm serve`) + **Whisper small int8** (`faster-whisper`) + **Kokoro TTS**
(voz `kokoro_em_alex`), con panel Angular Three, carcasa tipo *fidget walkie*
en CadQuery/STEP/STL y código M4/M5 (GPIO/LED + swap de modelos) listo con
tests simulados. Lo que falta es **medirlo y validarlo en la Pi 5 de 8 GB**
(Phase 1) y después hardware/impresión.

## Estado actual (Mac)

### Qué funciona ya
- Daemon headless (`walkie`): máquina de estados, PTT, barge-in, streaming de
  tokens, TTS por frases con overlap, memoria de conversación.
- LLM: `litert_http` (activo) + `litert_session`, `onnx_genai`, `llama_cpp`
  disponibles para experimentos (Phi-4-mini aparcado).
- STT: **Whisper small** (`stt.backend: whisper`, `model: small`, `int8`,
  `beam_size: 1`); Moonshine sigue disponible como alternativa.
- TTS: Moonshine TTS con voz **`kokoro_em_alex`** (24 kHz nativo, resample solo
  si hace falta, velocidad configurable `audio.tts_speed`).
- Panel Angular en `http://127.0.0.1:8765`:
  - vista 3D con **STL reales** exportados por CadQuery (carcasa fidget),
  - LED RGB según estado/modelo, PTT iluminado al escuchar,
  - controles: PTT mantener, dial de idioma, reiniciar charla,
  - UI táctil rediseñada (escenario azul perforado + deck papel), responsive,
  - API: `GET /api/health`, `GET /api/state`, `GET /api/events` (SSE),
    `POST /api/input`.
- Carcasa **fidget walkie** en `hardware/case/generate.py` (CadQuery):
  - 68 × 136 × 38 mm, cuerpo amarillo, antena con punta roja, perilla naranja
    (idioma), PTT lateral naranja, altavoz circular plateado, lente RGB,
    botones rojo/verde/azul, panel frontal negro perforado, tapa trasera con
    4 tornillos, abertura USB-C inferior.
  - Exportes: `hardware/case/exports/*.step` + `assembly.stl` +
    `print-plate.stl` (148×200 mm) + `small-parts.stl` (126×86 mm) +
    `coupon.stl`.
  - Nota: los `.scad` de `hardware/case/` son borrador antiguo (no coinciden
    con el rediseño); la fuente canónica es `generate.py`.
- Deploy/bench listo para la Pi:
  - `scripts/download_models.sh` / `just models`: importa Gemma 4 E2B como
    `gemma4-e2b` y pre-descarga Whisper small.
  - `deploy/install-pi.sh`: paquetes + `uv sync --no-dev --extra voice` +
    modelos + systemd.
  - `docs/runbook-phase1.md`: comandos exactos para E04/E05/E01/E02/E03/E08 y
    checklist de resultados.
  - `scripts/bench.py`: E01/E02/E03/E08 + `--experiment E08 --e2e --wav <wav>`
    (Whisper→Gemma→Kokoro con audio simulado, sin hardware).
  - `scripts/exp_e04.py --backend moonshine|whisper|both`.
- M4/M5:
  - `walkie/hw/gpio.py`: PTT/MODEL/RESET + **encoder rotativo LANG**
    (`gpiozero`; pines `gpio.lang`/`lang_b` = 22/24), inyectable para tests.
  - `walkie/hw/led.py`: `GpioLed` WS2812 (`rpi_ws281x`), `NullLed`; LED por
    estado/modelo.
  - `walkie/manager.py`: swap stop-then-start, guard de RAM (`size_gb + 0.5 GB`),
    aviso hablado antes de parar el modelo antiguo.
  - Todo con tests simulados; **falta validación en hardware real (E10)**.

### Comandos útiles
```bash
just check          # 79 tests + basedpyright strict + ruff + persona
just dev            # cad + panel-build + daemon REAL (Gemma E2B + Whisper + Kokoro)
just dev-mock       # mismo loop con LLM/STT/TTS mock (sin sonido)
just dev-only       # reinicia daemon real sin reconstruir CAD/panel
just cad            # regenera STEP/STL + panel/public/models
just panel-build    # compila Angular a panel/dist
just models         # descarga/verifica Gemma 4 E2B + Whisper small
just replay <wav>   # STT -> LLM streaming -> TTS con tiempos
```

Estado git: limpio, últimos commits:
- `34d3163` rediseño fidget walkie (CadQuery + STL en panel + UI táctil)
- `7517c42` refresh exports STEP
- `9bb3c86` M4/M5 GPIO/LED + model manager
- `4bd6bc8` E04 Whisper/Moonshine + runbook
- `1a33ff2` deploy modelos + runbook + bench e2e
- `634dbee` prototipo Gemma 4 E2B + Whisper small + slot único

## Decisiones vigentes

| Tema | Decisión |
|---|---|
| Modelo por defecto | **Gemma 4 E2B** (LiteRT CPU). E2B ~1.4 GB pico y ~9 tok/s decode en Pi 5; E4B cabe (~3.1 GB) pero ~3.2 tok/s (~3× más lento), solo modo calidad opcional |
| STT prototipo | **Whisper small int8** (multilingüe, sin listas de keyterms); medir en Pi y bajar a `base`/`tiny` si hace falta |
| TTS | **Kokoro `kokoro_em_alex`**; alternativas Piper stock |
| Phi-4-mini | Aparcado (E06/E07) para prototipo |
| Voz clonada | **E13 último paso**: Piper fine-tuned; Qwen3-TTS 0.6B y VoxCPM2 descartados para Pi en tiempo real |
| Carcasa | CadQuery → STEP/STL (compatible Onshape); E11 cupón antes de imprimir |
| Licencia | Whisper MIT resuelve STT; **TTS `moonshine-voice` sigue siendo non-commercial** — decidir antes de distribuir |

## Lo que falta (al volver con la Pi)

### 1. Compras mínimas (ver `docs/shopping-list.md`)
- Pi 5 **8 GB**, fuente oficial 27 W USB-C, microSD A2 32–64 GB o NVMe,
  Active Cooler. Luego (Fase 2): HAT de audio + altavoz + botones/LED +
  batería; Fase 3: filamento/impresora o servicio de impresión.

### 2. Al llegar la Pi — Phase 1
Seguir **`docs/runbook-phase1.md`**:
1. Flashear Raspberry Pi OS **64-bit**, SSH, `PI_HOST=pi@... just deploy`,
   `bash deploy/install-pi.sh` (baja Gemma + Whisper y registra systemd).
2. **E04**: grabar clips reales (`recordings/es/*.wav`, `en/*.wav`) y correr
   `exp_e04.py --dir recordings/ --backend both --whisper-model small`; medir
   Whisper small vs base/Moonshine en Pi.
3. **E05**: medir carga frío/caliente, RSS y RAM libre reales (Gemma E2B,
   Whisper, TTS, sistema base); decidir `warm` flags y swap.
4. **E03/E01/E02/E08**: re-medir TTS, transportes http vs session y
   `bench.py --experiment E08 --runs 2 --json-out ...` + una pasada real de
   PTT end-to-end (`--experiment E08 --e2e --wav ...`).
5. Rellenar tablas en las cards + `specs/backlog.md` en el mismo commit.
6. Validar M4/M5 en hardware: GPIO botones + encoder rotativo + LED WS2812
   (puede requerir ajuste `rpi_ws281x`/overlay en Pi 5 → E10).
7. E09: elegir HAT vs USB mic/amp, medir consumo/batería, BOM definitiva.

### 3. Impresión 3D
- Imprimir `hardware/case/exports/coupon.stl` (E11), ajustar tolerancias en
  `generate.py` y regenerar con `just cad`.
- Medir HAT/batería reales y ajustar dimensiones internas antes de imprimir.
- Imprimir `print-plate.stl` + `small-parts.stl` (E12), montar y probar.

### 4. Último paso — voz clonada (E13)
- Grabar 30–60 min de voz, fine-tunear **Piper** en Mac/GPU, añadir backend
  `PiperTTS`, medir RTF/RSS en Pi; reglas en
  `specs/experiments/E13-voz-clonada-piper.md`.

### 5. Opcionales locales / limpieza
- Grabar audios reales para E04 y afinar voz/UX (`tts_speed`, voces Piper,
  VAD/recorte de silencios, persona).
- M7 panel: editar persona + rebuild, tabla bench, logs/volumen.
- Resolver licencia TTS (migrar a Kokoro ONNX/Piper si se distribuye).
- Actualizar/retirar los `.scad` antiguos si ya no se usan.

## Puntos de entrada al retomar
- Runbook Pi: `docs/runbook-phase1.md`
- Estado de experimentos: `specs/backlog.md`
- Lista de compras: `docs/shopping-list.md`
- Diseño 3D: `hardware/README.md` + `hardware/case/generate.py`
- Config activa: `config/app.yaml` (Gemma E2B + Whisper small) y
  `config/models.yaml` (slot único `gemma4-e2b`)
