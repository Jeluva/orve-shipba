# Orve en vivo

Página para la demo de Orve: transcribe en vivo lo que escucha y muestra, en tarjetas, cada herramienta que usa el agente (calendario, tareas, búsquedas en el segundo cerebro) y las sesiones hijas que lanza.

## Modo observador (el que abre por defecto)

La página no es parte del camino: mira el sistema real de Orve y muestra lo que pasa, venga de donde venga el pedido (celular, pendiente, otra compu).

```
Pendiente (ESP32) -> BLE -> app Orve del celular (transcribe con Groq) -> POST /ask al servidor del agente en la VM
```

- El server local abre `ssh runtime` (alias de `~/.ssh/config`) con un vigilante de solo lectura que sigue `~/.pendant-runtime/runtime.log` y los logs nuevos de `~/.pendant-runtime/claude/`. Si el ssh se corta, reconecta solo cada 3 s. No escribe nada en la VM.
- Cada `/ask` aparece como "Pedido desde el celular" con la IP que lo mandó, lo que recibe el agente (el pedido y, desplegable, el mensaje completo con contexto y transcript reciente), una tarjeta por tool, los subagentes colgando y la respuesta. Sale de `claude/<hora>-boton-<modo>.log`, donde el servidor guarda el stream-json completo de la sesión persistente.
- Las corridas automáticas (proactivo cada 5 min, resumen cada hora) aparecen como sesiones punteadas con su texto final: sus logs no guardan las tools.
- El resto de `runtime.log` (por ejemplo, "el celular chequeó el servidor") va como línea de sistema.
- La columna de transcripción lee cada 12 s `Transcripts/<día> Pendant iPhone.md` y `Pendant.md` del repo del vault en GitHub (`gh api`), o sea lo que sube la app.
- `python server.py --no-observer` lo apaga. El selector de arriba pasa al modo "Respaldo local" (micrófono, Bluetooth, agente local y demo); `?modo=local` o `?demo=1` abren directo ahí.

Límite: el servidor de la VM escribe el log de cada pedido con buffer, así que hoy las tarjetas de tools aparecen todas juntas al final del pedido (o cada 8 KB), no una por una. `pendant_agent_server-flush.patch` (dos `f.flush()` en `Session.send`) lo hace en vivo. Ya está aplicado en la VM.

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
- **Lo que hace el agente sí sale en segundos**: el servidor escribe el log de cada pedido en vivo.
- **El agente actúa solo con el botón**. Para que decir "Orve, ..." lo dispare sin botón hay que poner
  `PENDANT_WAKE=1` en `~/.pendant-runtime/env` de la VM y reiniciar `systemctl --user restart pendant-agent`.
  Ojo: con eso activo hace las cosas sin pedir OK.
- **Datos privados en pantalla**: las respuestas usan el calendario, mails y notas reales de Jero. Para el
  escenario conviene pedir cosas neutras (agendar algo, una tarea).

## Contrato BLE del pendiente (modo respaldo local) (para el firmware)

La página se conecta al pendiente con Web Bluetooth (botón "Conectar pendiente", Chrome o Edge en `http://127.0.0.1:8765`) y transcribe lo que llega.

| Qué | Valor |
|---|---|
| Nombre anunciado | `Orve` |
| Service UUID | `df1acf6a-3c40-4bfb-9198-236341cd6998` (incluilo en el advertising) |
| Characteristic de audio | `5f4ecf29-c4dc-4f64-a1d5-00df0a9bdc06`, propiedad NOTIFY |
| Characteristic de estado (reservada, la página todavía no la lee) | `39a2159d-c149-43ae-a13e-cc67311e0f46` |
| Formato | PCM 16 bits signed little endian, mono, **8000 Hz** (la página tiene un selector para 16000) |
| Paquetes | sin encabezado: cada notificación son muestras crudas, cantidad par de bytes, hasta MTU menos 3 (pedí MTU 247, o sea 244 bytes = 122 muestras) |

8 kHz son 16 KB/s, unas 66 notificaciones de 244 bytes por segundo. La página junta las muestras, corta en una pausa después de 3 s (o a los 6 s), arma un WAV y lo manda a `/chunk` con el chip "pendiente". La MTU la negocia el ESP32: Web Bluetooth no puede pedirla. Si la MTU queda en 23, cada notificación lleva 20 bytes y 8 kHz necesita 800 por segundo, que probablemente no entra: por eso hay que pedir 247.

Sketch mínimo de punto de partida (ESP32 con micrófono I2S tipo INMP441, core Arduino 2.x). **No está probado en hardware.**

```cpp
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLE2902.h>
#include <driver/i2s.h>

#define SERVICE_UUID "df1acf6a-3c40-4bfb-9198-236341cd6998"
#define AUDIO_UUID   "5f4ecf29-c4dc-4f64-a1d5-00df0a9bdc06"
#define SAMPLE_RATE  8000
#define PIN_SCK 4   // BCLK del INMP441
#define PIN_WS  5   // LRCL
#define PIN_SD  6   // DOUT  (L/R del mic a GND = canal izquierdo)

BLECharacteristic *audio;
bool connected = false;

class Cb : public BLEServerCallbacks {
  void onConnect(BLEServer *s) { connected = true; }
  void onDisconnect(BLEServer *s) { connected = false; s->startAdvertising(); }
};

void setup() {
  BLEDevice::init("Orve");
  BLEDevice::setMTU(247);
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new Cb());
  BLEService *svc = server->createService(SERVICE_UUID);
  audio = svc->createCharacteristic(AUDIO_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  audio->addDescriptor(new BLE2902());
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();

  i2s_config_t cfg = {
    .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
    .sample_rate = SAMPLE_RATE,
    .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,   // el INMP441 entrega 24 bits en 32
    .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
    .communication_format = I2S_COMM_FORMAT_STAND_I2S,
    .intr_alloc_flags = 0, .dma_buf_count = 8, .dma_buf_len = 256,
  };
  i2s_pin_config_t pins = { .bck_io_num = PIN_SCK, .ws_io_num = PIN_WS,
                            .data_out_num = I2S_PIN_NO_CHANGE, .data_in_num = PIN_SD };
  i2s_driver_install(I2S_NUM_0, &cfg, 0, NULL);
  i2s_set_pin(I2S_NUM_0, &pins);
}

void loop() {
  static int32_t raw[122];
  static int16_t out[122];          // 122 muestras = 244 bytes por notificación
  size_t got = 0;
  i2s_read(I2S_NUM_0, raw, sizeof(raw), &got, portMAX_DELAY);
  int n = got / 4;
  for (int i = 0; i < n; i++) out[i] = (int16_t)(raw[i] >> 14);   // ajustar ganancia: >> 13 más fuerte, >> 16 más bajo
  if (connected && n) { audio->setValue((uint8_t *)out, n * 2); audio->notify(); }
}
```

Con micrófono analógico (MAX9814 o similar) en vez de I2S: leer `analogRead` a 8 kHz con un timer (cada 125 us), restar el punto medio (unos 2048), escalar a 16 bits (`<< 4`) y mandar de a 122 muestras igual que arriba.

Para probar el camino sin el pendiente: botón "Simular pendiente". Manda `test_pendiente.wav` remuestreado a la frecuencia elegida, en paquetes de 122 muestras a tiempo real, por la misma función que recibe las notificaciones BLE.

## Arrancar

```
python server.py
```

Abre solo el navegador en http://127.0.0.1:8765 (usá Chrome o Edge: el micrófono necesita un navegador normal). Requiere Python 3.10+ y `requests`.

Opciones:

- `--port 8765` cambia el puerto.
- `--host 0.0.0.0` escucha en la red local, para que el colgante (ESP32) mande audio por WiFi. Por defecto solo localhost.
- `--no-open` no abre el navegador.
- Variable `ORVE_MODEL` (por defecto `sonnet`) elige el modelo del agente. `ORVE_AGENT=local` fuerza el agente local de respaldo.

## Cómo se usa

1. "Conectar pendiente": elegí "Orve" en el selector de Bluetooth. Es el camino principal en el escenario. El micrófono de la laptop y el modo demo quedan de respaldo.
2. "Micrófono laptop": graba el micrófono en trozos de 4 s, los manda a `POST /chunk` y cada frase aparece a la izquierda con su hora. Los trozos en silencio no se mandan y las frases típicas de silencio ("Gracias.", "Subtítulos...") se descartan.
3. Una frase que empieza con "Orve" (o "Orbe") se manda al agente. También se puede escribir el pedido y apretar "Preguntar".
4. Cada frase lleva un chip con su fuente: laptop, celular o pendiente.
5. A la derecha aparece la sesión del pedido, una tarjeta por herramienta (en curso, ok o error con un resumen) y la respuesta final. Los subagentes cuelgan de la sesión que los lanzó.

## Agente

Corre Claude Code sin interfaz (`claude -p ... --output-format stream-json`) dentro del vault, con estas herramientas solamente: Read, Grep, Glob, Task y Bash limitado a `python Sync/google_calendar.py` y `python Sync/google_tasks.py`. Usa el login del CLI de Claude de esta PC.

Si el CLI no tiene sesión iniciada (`claude auth status` dice `loggedIn: false`), cae solo a un agente local de respaldo que entiende "agendame <día> a las <hora> <qué>", "anotame una tarea ..." y "qué tengo en la agenda", y llama a los mismos scripts con las mismas tarjetas. Para usar el agente completo, en una terminal: `claude auth login` (o `claude setup-token` y definir `CLAUDE_CODE_OAUTH_TOKEN`) y reiniciar el server.

## Modo demo

Botón "Modo demo" o http://127.0.0.1:8765/?demo=1. Reproduce una secuencia guardada (frases, un "Orve, agendame...", sus tarjetas y un subagente) sin micrófono, sin Groq y sin agente. No crea nada real. Para salir, apretá "Modo demo" de nuevo o "Limpiar".

## Frases desde el celular: `POST /phrase`

Camino alternativo: si el pendiente se conecta por BLE al celular en vez de a la laptop, la app Orve transcribe y empuja cada frase ya transcripta a este server. En el diagrama el tramo del medio dice Celular.

```
Pendiente (ESP32) -> BLE -> Celular (app Orve, transcribe) -> POST /phrase -> Agente -> Tools
```

- `POST /phrase` con JSON: `{"text": "Orve, agendame ...", "ts": "2026-12-13T17:40:05-03:00", "source": "iphone"}`.
- `source`: `iphone`, `esp32` o `laptop` (también acepta `android`). Define el chip de la frase: celular, pendiente o laptop.
- `ts` es opcional (ISO 8601); si falta, usa la hora de llegada.
- La frase se muestra igual que las del micrófono y, si empieza con "Orve", dispara al agente. Respuesta: `{"ok": true, "text": "..."}`.
- El server tiene que arrancar con `python server.py --host 0.0.0.0` y el celular en la misma red WiFi que la laptop. URL: `http://<ip de la laptop>:8765/phrase` (la IP sale de `ipconfig`). Puede hacer falta permitir Python en el firewall de Windows la primera vez. Tiene CORS abierto.

Prueba desde la laptop:

```
curl -X POST -H "Content-Type: application/json" -d "{\"text\": \"Hola desde el celular\", \"source\": \"iphone\"}" http://127.0.0.1:8765/phrase
```

Arriba de la página hay un diagrama de ese camino que ilumina el tramo activo: de dónde vino la frase, cuándo trabaja el agente y cuándo corre una tool.

## Audio crudo: `POST /audio` (secundario, por si algún día el ESP32 manda por WiFi)

- Cuerpo: PCM crudo, 16 kHz, mono, 16 bits little endian (signed). También acepta un WAV completo (si empieza con `RIFF`).
- Header opcional `X-Sample-Rate` si no es 16000.
- Conviene mandar trozos de 3 a 5 s (96 a 160 KB de PCM). Menos de 2 KB se ignora.
- Respuesta JSON: `{"ok": true, "text": "..."}`. Lo transcripto entra al mismo flujo (aparece con el chip "pendiente" y dispara al agente si empieza con "Orve").
- El server tiene que arrancar con `--host 0.0.0.0` y la laptop y el ESP32 en la misma red. URL: `http://<ip de la laptop>:8765/audio`. Puede hacer falta permitir Python en el firewall de Windows.

Ejemplo de prueba desde la laptop:

```
curl -X POST --data-binary @trozo.pcm http://127.0.0.1:8765/audio
```

## Otros endpoints

- `GET /events`: eventos por SSE (`transcript`, `session_start`, `tool_start`, `tool_end`, `thinking`, `session_end`, `error`, `reset`). Al conectarse repite los últimos 300.
- `POST /phrase`: frase ya transcripta (ver arriba).
- `POST /ask` con `{"text": "..."}`: manda un pedido al agente.
- `POST /reset`: limpia el historial.
- `GET /health`: estado (si hay key de Groq y si el agente está logueado).

## Transcripción

Groq, `whisper-large-v3-turbo`, idioma español. La key sale de `GROQ_API_KEY` o de los mismos archivos que usa `~/live-transcribe`. Nunca se muestra ni se guarda en este proyecto.

## Límites conocidos

- El agente procesa un pedido por vez; los demás esperan en cola.
- El panel "Lo que recibe el agente" muestra el pedido exacto y, desplegable, el contexto que se le agrega.
- Con el agente completo, cada pedido tarda entre 10 y 30 s (arranque del CLI más el modelo). El de respaldo tarda 2 o 3 s.
- Los cortes cada 4 s pueden partir una palabra entre dos frases.
- El navegador integrado de algunas apps bloquea el micrófono y Bluetooth: usar Chrome o Edge.
- Pedidos como "qué tengo en la agenda" muestran eventos reales del calendario en el proyector.
- Sin internet no hay transcripción ni agente: usar el modo demo.
