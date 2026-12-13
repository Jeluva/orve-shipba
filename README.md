# Orve en ShipBA (2026-12-13)

Todo lo que armamos hoy para la hackathon.

| Carpeta | Qué es |
|---|---|
| `web/` | La web en vivo de Orve: muestra lo que escucha y lo que hace el agente, mirando el servidor real |
| `video/` | Video del pitch de la primera idea (Remotion, 1:55) en `video/out/producto.mp4` |
| `detector/` | Prototipo del detector de errores entre agentes (primera idea, la dejamos) |
| `idea-descartada-errores-entre-agentes.md` | Brief de esa primera idea |

## La web (`web/`)

No es parte del camino: solo mira. El camino real es

Pendiente (ESP32) → BLE → app Orve del celular → transcribe con Groq → con el botón, POST /ask al servidor del
agente en la VM (`pendant-agent`, puerto 8787 por Tailscale) → sesión de Claude con tools y conectores.

La web se engancha por ssh a la VM y sigue en vivo `~/.pendant-runtime/runtime.log` y el log de cada pedido
(`~/.pendant-runtime/claude/*-boton-*.log`, con todas las tool calls). La transcripción la lee del vault cada 5 s.

Arrancar:

```
cd web
python server.py
```

y abrir http://127.0.0.1:8765 en Chrome. Más detalle en `web/README.md`.

### Qué necesita la compu que la corra

Hoy anda en la compu de Jero porque tiene todo esto. En otra compu falta:

- **ssh a la VM**: el alias `runtime` (Tailscale 100.116.80.55, usuario ubuntu) con la llave de Jero.
- **gh logueado con acceso** al repo privado del vault (`Jeluva/yt-journal-vault`), de donde lee la transcripción.
- Para el modo de respaldo (micrófono de la compu o pendiente por Bluetooth): una key de Groq y `claude` logueado.

### Lo que hay que saber para la demo

- **Latencia de la transcripción**: el celular junta 10 s de habla antes de transcribir (y sube "Al momento" si
  está así en Ajustes, Guardado, Subir las notas). Hablando seguido son 20 a 30 s hasta que aparece. Los valores
  están en `ios/Core/Chunker.swift` del repo de Orve (`targetChunkMs`, `minChunkForEarlyFlushMs`,
  `flushAfterSilenceMs`).
- **Lo que hace el agente sí sale en segundos**: el servidor escribe el log de cada pedido en vivo (parche de
  `web/pendant_agent_server-flush.patch`, ya aplicado en la VM).
- **El agente actúa solo con el botón**. Para que decir "Orve, ..." lo dispare sin botón hay que poner
  `PENDANT_WAKE=1` en `~/.pendant-runtime/env` de la VM y reiniciar `systemctl --user restart pendant-agent`.
  Ojo: con eso activo hace las cosas sin pedir OK.
- **Datos privados en pantalla**: las respuestas usan el calendario, mails y notas reales de Jero. Para el
  escenario conviene pedir cosas neutras (agendar algo, una tarea).
