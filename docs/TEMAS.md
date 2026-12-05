# Temas: cómo se agrega un diseño nuevo

Un tema es una carpeta en `temas/<id>/`. El motor no tiene diseños propios. Lo que se ve está en estos archivos, y cambiarlos no requiere tocar código.

```
temas/<id>/
├── tema.json          nombre, descripción, colores de zona, etiquetas, posición sugerida
├── widgets/
│   ├── velocidad.svg  un SVG por instrumento; el nombre del archivo es el id del instrumento
│   ├── fc.svg
│   └── …
└── muestra.png        hoja de muestra; la genera `tema muestra` (o el servicio cuando el tema cambia)
```

## Flujo

```bash
cd ~/telemetria
.venv/bin/python telemetria.py tema nuevo montana --desde cinema --nombre "Montaña"   # copia un tema
# editar temas/montana/widgets/*.svg (Inkscape, VectorCraft o a mano) y temas/montana/tema.json
.venv/bin/python telemetria.py tema validar montana    # dice qué está mal, si algo
.venv/bin/python telemetria.py tema muestra montana    # temas/montana/muestra.png con datos de ejemplo
.venv/bin/python telemetria.py tema muestra montana --actividad 2026-11-21_1145_cycling   # con datos reales
```

En cuanto el tema valida, aparece en la sección Videos del tablero Fitness y en `telemetria.py temas`. Cambiar un tema hace que los proyectos que lo usan se vuelvan a generar: la firma de cada proyecto incluye las fechas de modificación de sus SVG.

## Instrumentos

| id | Qué muestra | Tipo | Requiere en el FIT |
|---|---|---|---|
| `velocidad` | km/h, suavizada 5 s | instantáneo | velocidad |
| `ritmo` | min/km | instantáneo | velocidad |
| `fc` | lpm y zona del reloj (Z0–Z5) | instantáneo | FC |
| `cadencia` | rpm en bici; pasos/min a pie | instantáneo | cadencia |
| `potencia` | W | instantáneo | potencia |
| `pendiente` | % en una ventana de 40 m | instantáneo | altitud y distancia |
| `altitud` | m, con perfil | acumulado | altitud |
| `distancia` | km | acumulado | distancia |
| `ruta` | mapa GPS con el avance (toda la ruta, norte arriba) | acumulado | posición |
| `mapa` | mapa que sigue: la ruta alrededor del punto, girada para que el rumbo vaya arriba | acumulado | posición |
| `mapa3d` | mapa inclinado: la cámara detrás y arriba del punto, con la ruta por delante en perspectiva | acumulado | posición |
| `tiempo` | cronómetro activo, sin pausas | acumulado | — |
| `hora` | hora local | acumulado | — |
| `temperatura` | °C del reloj | instantáneo | temperatura |

Un tema no tiene que traer todos. Si falta un SVG, ese instrumento no se ofrece con ese tema.

## `tema.json`

```json
{
  "nombre": "Cinema",
  "descripcion": "Una línea que se ve en el selector del tablero",
  "autor": "frai",
  "version": 1,
  "lienzo": {"ancho": 3840, "alto": 2160},
  "escala": 1.0,
  "colores_zonas": ["#c9ced6", "#7fd3ff", "#5fe3a1", "#ffe08a", "#ffb86b", "#ff6b8b"],
  "etiquetas": {"fc": "HEART RATE"},
  "unidades": {"velocidad": "KM/H"},
  "disposicion": {"velocidad": {"x": 0.035, "y": 0.76}},
  "en_pausa": "ocultar"
}
```

- **lienzo**: el cuadro para el que se diseñan los tamaños. Con 3840 de ancho, un widget de 700 px ocupa el 18 % del ancho del video. La vista previa reduce todo en proporción.
- **escala**: multiplica el tamaño de salida de los PNG. Por ejemplo, 0.5 sirve para un timeline 1080p.
- **colores_zonas**: seis colores, de Z0 (por debajo de la zona 1) a Z5. Los límites salen del propio reloj (`time_in_zone` del FIT).
- **etiquetas / unidades**: reemplazan el texto de `texto:etiqueta` y `texto:unidad` (las predeterminadas están en español).
- **disposicion**: la esquina superior izquierda de cada widget, en fracción del cuadro (0–1). Solo la usa la vista previa; en Resolve cada instrumento va en su pista y se mueve a mano.
- **en_pausa**: `ocultar` (predeterminado) u `ocultar_todo`, que oculta también los acumulados cuando el widget no trae una vista de pausa.

## Los SVG

- La raíz necesita `width` y `height` en píxeles, o un `viewBox`. Ese es el tamaño del PNG.
- El fondo es transparente. Lo que no se dibuja queda transparente en el PNG.
- **Todo vectorial.** Los PNG salen del dibujo del SVG (librsvg, cuadro a cuadro). `tema validar` rechaza `<image>` (fotos o PNG incrustados, también en `data:`) y referencias a otros archivos (`href="otro.svg#…"`); solo se admiten las internas (`#id`). Un patrón de píxeles se dibuja con `<rect>` o `<path>`.
- Las fuentes se buscan con fontconfig en fry (`fc-list`). Las que ya se usan: Montserrat, Anton, Dela Gothic One, IBM 3270, Inconsolata, DejaVu y Noto. Una fuente nueva se instala en `~/.local/share/fonts` antes de usarla.
- **Si el nombre de la familia tiene números, va entre comillas:** `font-family="'IBM 3270'"`. Sin comillas, librsvg lo descarta y usa una serif. `IBM 3270 Semi-Condensed` no resuelve ni en `fc-match`.
- librsvg ignora `font-variant-numeric: tabular-nums` y `font-feature-settings`. Para que los números no bailen, usa una fuente monoespaciada o alinea a la derecha.
- librsvg admite filtros (sombra con `feGaussianBlur`), degradados, máscaras y `clipPath`. No ejecuta scripts ni animaciones SMIL: el movimiento lo da el motor, cuadro a cuadro.
- Para números que no bailen, alinea a la derecha (`text-anchor="end"`) y pon la unidad a la derecha de ese punto.
- `font-variant="small-caps"` sí funciona en librsvg (Editorial lo usa en los rótulos).
- Un espacio al final de un `<tspan>` seguido de otro `<tspan>` se pierde («mín. » + valor sale «mín.2,110»): separa con `dx`.
- Fuentes probadas (2026-12-02): **Noto Serif Display** tiene todas las cifras del mismo ancho (un cronómetro alineado a la izquierda no baila); **Future Earth** no trae «°» ni «−» (U+2212): dibuja el grado en el SVG; en **Liner** el «1» parece «7»; **Bitstream Charter** (Type 1) no la dibuja librsvg y cae a una sans.
- La hoja de muestra pone la descripción en dos líneas como mucho: más de ~280 caracteres se corta.
- librsvg ignora `dominant-baseline`: el centrado vertical se hace a mano con la `y` de la línea base.
- **Ubuntu Sans** es variable (ancho y peso): `font-stretch="condensed"` como atributo sí da la versión condensada en cualquier peso (Taller la usa con `font-weight="800"`); `style="font-stretch:75%"` se ignora y la familia «Ubuntu Sans Condensed» no existe (cae a otra fuente).
- Los filtros cuestan por cada paso sobre toda su área: un contorno con `feMorphology` + dos `feFlood`/`feComposite` llevó un perfil de 18 a 240 ms por cuadro. Un desenfoque corto del alfa, una tabla de alfa y un desplazamiento para la sombra lo dejan en ~45 ms.
- **FilmCraft mezcla los píxeles semitransparentes en luz lineal** (medido el 2026-12-03): las sombras suaves se ven más claras y los brillos más fuertes que en la vista previa. Para que se lea sobre cielo, usa una sombra corta y marcada (2–5 px, opacidad 0.6 o más) o un contorno oscuro fino, no solo un desenfoque amplio y tenue.
- Con `letter-spacing` y `text-anchor="end"`, librsvg no suma espacio después del último carácter (importa al alinear cifras con celdas, como en un odómetro).
- Las fuentes `Px …` (IBM VGA8, ToshibaLCD…) solo traen el juego de caracteres de DOS: sin Á/Í/Ó/Ú. El cero de `Px ToshibaLCD 8x8` va cruzado.
- `arco:valor` con vuelta completa (`data-a0="0" data-a1="360"`) se dibuja también al 100 % (antes desaparecía; corregido el 2026-12-02).

### Qué cambia con los datos: `data-tm`

Cualquier elemento puede llevar `data-tm="acción:argumento"`. Varias acciones se separan con `;`, por ejemplo `data-tm="barra:valor; zona:fill"`. Inkscape conserva los atributos `data-*` si se guarda como **SVG de Inkscape**.

| Acción | En | Qué hace | Atributos |
|---|---|---|---|
| `texto:valor` | `<text>` o `<tspan>` | el valor ya formateado (`148`, `12.34`, `1:23:45`, `5:12`) | — |
| `texto:entero` / `texto:decimal` | texto | `12` y `.34`, para tamaños distintos | — |
| `texto:unidad` / `texto:etiqueta` | texto | `km/h`, `VELOCIDAD` (o lo de `tema.json`) | — |
| `texto:zona` | texto | `Z0`–`Z5` (solo `fc`) | — |
| `texto:max` / `texto:min` / `texto:total` | texto | máximo de la actividad (fc, velocidad, altitud), mínimo (altitud), total (distancia, tiempo) | — |
| `texto:escala_min` / `texto:escala_max` | texto | los extremos de la escala, para numerar un medidor: los `data-min`/`data-max` de la raíz del SVG; si la raíz no los trae, los del primer `girar`/`arco`/`barra` que los traiga; si nadie, los de `auto` | — |
| `texto:escala_25`, `texto:escala_50`… | texto | el valor a ese porcentaje de la misma escala (cualquier entero de 0 a 100), para numerar marcas intermedias de un medidor `auto`. `tema validar` los acepta desde el 2026-12-03 (antes los marcaba como error aunque el motor sí los pintaba) | — |
| `girar:valor` | cualquiera | gira el elemento según el valor (una aguja) | `data-cx`, `data-cy` (centro, en coordenadas del elemento), `data-a0`/`data-a1` (grados en el mínimo y el máximo; 0 = arriba, sentido horario; predeterminado −120/120), `data-min`/`data-max` |
| `arco:valor` | `<path>` | dibuja un arco de `a0` hasta el ángulo del valor (un medidor de anillo) | `data-cx`, `data-cy`, `data-r`, `data-a0`, `data-a1`, `data-min`, `data-max` |
| `barra:valor` | `<rect>` | ancho proporcional (o alto si `data-eje="y"`, creciendo hacia arriba) | `data-largo` (largo lleno; si no, el ancho/alto del rect), `data-eje`, `data-min`, `data-max` |
| `opacidad:valor` | cualquiera | opacidad proporcional | `data-min`, `data-max` |
| `zona:fill` / `zona:stroke` | cualquiera | color de la zona de FC actual | — |
| `ruta:completa` | `<path>` | toda la ruta GPS dentro de la caja | `data-x`, `data-y`, `data-w`, `data-h`; `data-ventana="clip"` limita al tramo del clip |
| `ruta:hecha` | `<path>` | la ruta hasta el momento actual | igual |
| `ruta:punto` | `<circle>` (o un grupo: se traslada) | la posición actual | igual |
| `perfil:completo` / `perfil:hecho` / `perfil:punto` | `<path>` / `<circle>` | el perfil de altitud contra distancia; `data-relleno="1"` lo cierra hacia abajo para rellenar | igual que ruta |
| `mapa:completa` / `mapa:hecha` / `mapa:pendiente` | `<path>` | la ruta vista por la cámara del mapa (ver abajo): toda, lo hecho hasta el punto o lo que falta desde el punto. Solo se escribe lo que cae cerca de la caja | `data-largo` (metros: solo los últimos o siguientes), `data-ancho` (metros: una cinta rellena en lugar de una línea; en 3D se angosta a lo lejos) |
| `mapa:rejilla` | `<path>` | líneas fijas al terreno cada `paso` metros (norte-sur y este-oeste): se mueven y giran con el avance | — |
| `mapa:punto` | grupo | se traslada al punto y gira con el rumbo (dibújalo apuntando hacia arriba) | — |
| `mapa:norte` | grupo | el norte: gira alrededor de `data-cx`,`data-cy`; con `data-r`, en cambio, orbita a esa distancia sin girar (una «N» que siempre se lee) | `data-cx`, `data-cy`, `data-r` |
| `mapa:inicio` / `mapa:meta` | grupo | se traslada al inicio o a la meta de la ruta; se oculta si queda fuera de la caja o detrás de la cámara | — |
| `estado:activo` / `pausa` / `sindatos` / `fin` | cualquiera | el elemento solo se ve en ese estado (se pueden poner varios: `estado:pausa,fin`) | — |

`data-min` y `data-max` aceptan un número o `auto`. Con `auto` los límites salen de la actividad: la FC va del mínimo redondeado al máximo del reloj, y la velocidad de 0 al máximo redondeado a 10 km/h. En `ritmo`, `data-min="480" data-max="180"` (8:00 a 3:00 min/km) llena la barra cuando se va más rápido.

### Mapas que siguen: `data-mapa` (2026-12-04)

`mapa` y `mapa3d` llevan la cámara en la raíz del SVG: `data-mapa="vista:3d; metros:110; inclinacion:30"`.
Todas las capas `mapa:*` del widget usan esa cámara. `tema validar` revisa claves y rangos.

| Clave | Qué es | Predeterminado |
|---|---|---|
| `vista` | `sigue` (cenital, rumbo arriba), `norte` (cenital, norte arriba; la flecha gira) o `3d` (inclinada detrás del punto) | `sigue` |
| `caja` | `x y ancho alto` del mapa dentro del SVG | todo el SVG |
| `metros` | medio ancho de la caja en metros (en 3D, a la distancia del punto) | 300 (2D) · 200 (3D) |
| `ancla` | fracción del alto de la caja donde queda el punto | 0.5 (2D) · 0.7 (3D) |
| `inclinacion` | 3D: grados de la mirada bajo el horizonte (menos = más horizonte) | 40 |
| `campo` | 3D: campo de visión horizontal, en grados | 60 |
| `lejos` | 3D: metros hacia delante que se dibujan | 2500 |
| `relieve` | 3D: exageración de la altitud de la ruta | 1.5 |
| `paso` | metros entre líneas de `mapa:rejilla` | automático (≈ metros / 2.5, redondo) |
| `giro` | segundos de suavizado del rumbo (que la cámara no tiemble con el GPS) | 1.2 |

- La ruta que se dibuja es la de los registros remuestreada cada 2 m y suavizada 5 m (el GPS a 1 Hz zigzaguea 1–2 m y de cerca se nota). La posición de cada cuadro va sobre esa ruta, así que la flecha nunca se sale de la línea.
- El rumbo sale de un punto ~0.12 × `metros` adelante y otro atrás sobre la ruta: la cámara empieza a girar antes de la vuelta. En una ida y vuelta por la misma calle gira 180° en unos 3 s.
- En pausa el mapa se congela (acumulado); antes de empezar, vacío; al terminar, quieto en la meta.
- Sin mapa base: no hay calles ni teselas (nada sale de fry ni del repositorio); el fondo, la rejilla y el marco son del tema.
- Cada cuadro mueve la cámara, así que casi todos los PNG son distintos (≈ 35–60 ms por cuadro con librsvg).
- Los SVG de los temas salen de `herramientas/temas/gen_mapas.py` (un estilo por tema); en 3D conviene una máscara que desvanezca la parte de arriba (la distancia) y la ruta como cinta (`data-ancho`), con `data-largo` en `pendiente` para que las vueltas futuras por la misma calle no se enciman.

### Estados de cada cuadro

| Estado | Cuándo | Qué se ve si el widget no trae `estado:…` |
|---|---|---|
| antes | el video empezó antes que la actividad | nada (PNG vacío) |
| activo | cronómetro corriendo | el valor |
| pausa | cronómetro detenido en Garmin | instantáneos: nada; acumulados: congelados |
| sindatos | hueco de registros (> 12 s) con el cronómetro corriendo | instantáneos: nada |
| fin | el video sigue después de terminar la actividad | instantáneos: nada; acumulados: el valor final |

Si el widget trae elementos con `estado:pausa` (por ejemplo, una etiqueta «PAUSA»), en pausa se pinta y se ven esos elementos, con el valor congelado o `--`.

## Revisar un diseño

`tema muestra` pinta cada instrumento sobre un fondo que va de oscuro a claro, para ver si se lee sobre sombra y sobre cielo, e incluye `tiempo` en pausa. `--momento 0.8` pinta otro punto de la actividad y `--actividad <id>` usa datos reales.

En las carreras y caminatas, `texto:unidad` de cadencia dice `ppm` (pasos por minuto) en lugar de `rpm`. Para ver el resultado en movimiento, crea un proyecto con un clip corto: la vista previa queda en `~/Videos/Telemetria/<proyecto>/<clip>/vista-previa.mp4` y en el tablero.
