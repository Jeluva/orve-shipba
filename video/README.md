# Video del pitch

Animación de unos 2 minutos (1920x1080, 30 fps) hecha con Remotion. Sale en `out/producto.mp4`.

## Re-renderizar

```
cd C:\Users\jejol\Documents\shipba-video
npx remotion render src/index.ts Main out/producto.mp4 --codec=h264
```

(es lo mismo que `npm run render`). Para ver y ajustar en vivo: `npm run studio`.

Un cuadro suelto, para revisar sin renderizar todo:

```
npx remotion still src/index.ts Main out/cuadro.png --frame=1000
```

## Dónde cambiar cosas

- `src/textos.ts`: todos los textos visibles.
  - `PRODUCT_NAME`: nombre del producto. Vacío no se muestra; si lo completan, aparece en el cierre arriba del nombre del equipo.
  - `TEAM_NAME`: nombre del equipo.
  - `FRASE`: la frase de la solución (se usa en la escena 4 y en el cierre).
- `src/Video.tsx`: la animación. `ESCENAS` arriba de todo tiene la duración de cada escena en segundos; el largo total sale de esa suma. Colores en `C`.

Después de cualquier cambio hay que volver a correr el render.
