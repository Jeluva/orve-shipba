# Orve en ShipBA (2026-12-13)

Orve es un pendiente que te colgás en el pecho: le hablás y hace cosas por vos. Le decís "agendame una reunión
con Tomy el martes a las 10" o "anotá que tengo que comprar el cable" y un agente con acceso a tu calendario,
tareas, mails y notas lo resuelve y te contesta en voz. No abrís ninguna app: es una entrada por voz para el
software que ya usás.

Cómo anda:

```
Pendiente con micrófono → Bluetooth → app Orve en el celular (transcribe) → botón → agente en el servidor (Claude con herramientas) → lo hace y contesta
```

## Qué hay acá

| Carpeta | Qué es |
|---|---|
| `web/` | Página para la demo: muestra en vivo lo que escucha Orve y cada cosa que hace el agente, herramienta por herramienta. Solo mira el servidor real, no es parte del camino |
| `video/` | Video del pitch de la primera idea (1:55), en `video/out/producto.mp4` |
| `detector/`, `idea-descartada-errores-entre-agentes.md` | La idea de la mañana (detectar errores entre agentes), que dejamos a las 14:00 por Orve |
| `PROMPT-PARA-TOMY.md` | Prompt para dejar la web andando con el servidor de Tomy |

## Correr la web

```
cd web
python server.py
```

Y abrir http://127.0.0.1:8765 en Chrome. Qué necesita la compu, notas para la demo y el contrato Bluetooth del
pendiente: [`web/README.md`](web/README.md).
