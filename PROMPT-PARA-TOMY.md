Necesito dejar andando para la demo de ShipBA de hoy una web que muestre en vivo lo que hace Orve, pero contra MI servidor de Orve, no el de Jero.

Repo: https://github.com/Jeluva/orve-shipba (clonalo; la parte que importa es web/). Leé primero README.md y web/README.md.

Qué es la web: un observador pasivo. No transcribe ni llama al agente: solo mira el sistema real y muestra en una página "Lo que escucha" (la transcripción) y "Lo que hace" (cada pedido al agente, las tools que usa una por una, los subagentes y la respuesta). Hoy está hecha para el servidor de Jero: web/observer.py abre `ssh runtime` a su VM y sigue con `tail -F` dos cosas del servidor Python de Jero (Sync/pendant_agent_server.py de su vault):
- ~/.pendant-runtime/runtime.log (una línea por pedido: "botón: llegó /ask desde IP (modo): 'pregunta'" y otra al terminar)
- ~/.pendant-runtime/claude/<hora>-boton-<modo>.log (el mensaje que recibe Claude y después todo el stream-json de la sesión, con tool_use, tool_result y result)
La transcripción la lee del repo privado del vault de Jero con `gh api` cada 5 s.

Qué quiero:
1. Averiguá dónde corre mi Orve (el server/ Node del repo Jeluva/orve, en mi VM o donde lo tenga) y cómo registra cada pedido al agente: dónde queda la pregunta, la respuesta y, sobre todo, el stream de Claude con las tool calls. Si no lo registra en un archivo, agregá lo mínimo para que lo escriba en vivo (una línea JSON por evento del stream, con flush después de cada línea), sin cambiar cómo contesta ni frenar los pedidos si falla la escritura.
2. Adaptá web/observer.py para que siga MIS logs (por ssh a mi VM o local si corre en esta compu) y los convierta en los mismos eventos que ya usa la página. No cambies index.html salvo que haga falta: los eventos que espera están en observer.py.
3. La transcripción: que la lea de donde mi app la sube (mi servidor recibe la nota del día en POST /ask/transcripts, o mi repo de notas si uso GitHub). Que no dependa del vault de Jero.
4. La voz: mi servidor usa Azure si tiene AZURE_SPEECH_KEY y AZURE_SPEECH_REGION en el .env (si no, ElevenLabs). Confirmá que estén y que la llamada ("Orve, hablame") ande con la app Android 0.10.0 (release v0.10.0 de Jeluva/orve, ya publicado).
5. Para que la demo sea autónoma: que decir "che Orve, ..." dispare el pedido sin apretar el botón (la 0.10.0 ya lo trae en Android); verificá que mi servidor lo acepte.
6. Probalo de punta a punta: un pedido de solo lectura desde el celular tiene que aparecer en la web con sus tools una por una. Corré `python server.py` dentro de web/ y abrí http://127.0.0.1:8765 en Chrome.

Cuidado:
- En la demo se proyecta: que las respuestas no muestren datos privados (mejor pedir algo neutro, como agendar algo).
- No subas keys ni tokens al repo.
- Hay hasta las 17:30. Priorizá que el pedido y las tools se vean en vivo; lo demás después.
