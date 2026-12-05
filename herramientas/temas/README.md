# Generadores de temas

Los SVG de **Neón**, **Editorial**, **LCD** y **Tablero** (2026-12-02) y de los siete temas del 2026-12-03 salieron de estos scripts: calculan ángulos de
agujas, marcas de escala y capas de brillo con exactitud. Para cambiar uno de esos temas se puede editar el SVG a mano
(como cualquier tema) o cambiar el script y volver a generar.

- `gen_neon.py <carpeta>` y `gen_editorial.py <carpeta>`: escriben `tema.json` y `widgets/` en `<carpeta>`.
- `gen_lcd.py` y `gen_tablero.py`: escriben en `../out/<id>` relativo al script; cambia `OUT` o copia el resultado.
- `gen_suizo.py <carpeta>` (2026-12-03): **Suizo**, cartel del estilo tipográfico internacional (bloques planos, Nimbus
  Sans Bold). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/suizo`) y avisa si la cifra más larga posible se
  saldría de su bloque o si dos widgets de la disposición quedan a menos de 24 px.
- `gen_arcade.py <carpeta>` (2026-12-03): **Arcade**, HUD de videojuego de 16 bits (marcos de píxeles con sombra
  dura, fuente 8x8 `Px TandyNew TV`). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/arcade`) y avisa si
  dos widgets de la disposición se enciman o salen del cuadro. El ancho de cada pestaña sale de los rótulos del script.

- `gen_taller.py <carpeta>` (2026-12-03): **Taller**, medidores flotantes sin paneles (anillo, barra de segmentos, cuarto de arco, cuña, perfil con etiqueta que sigue al punto, ruta) en azul noche, naranja quemado y menta; cifras Ubuntu Sans condensada 800 y contorno con un filtro de 4 primitivas (unas 4 veces más barato en librsvg que feMorphology + floods). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/taller`) y avisa si una cifra larga se sale o si dos widgets se enciman.
- `gen_glaciar.py <carpeta>` (2026-12-03): **Glaciar**, hielo luminoso sin paneles (cifras cian de Ubuntu Sans con halo corto y filete oscuro, bloque 2×2 con íconos de línea, perfil de altitud a todo lo ancho del borde inferior con etiqueta que se desliza). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/glaciar`) y avisa si una cifra no cabe o si dos widgets se enciman.
- `gen_lima.py <carpeta>` (2026-12-03): **Lima**, técnico y plano en verde lima (Ubuntu Sans Mono, sombra dura sin difuminar, columna de cifras a la derecha, fila de datos chicos abajo a la izquierda, cinta de altitud rellena a todo lo ancho). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/lima`) y avisa si dos widgets se enciman.
- `gen_cumbre.py <carpeta>` (2026-12-03): **Cumbre**, blanco puro sin paneles como las referencias de montaña (iconos de línea junto a cifras Ubuntu Sans Condensed ExtraBold con la unidad chica, ruta con brillo, franja de perfil a todo lo ancho del pie con la cota sobre el punto, porcentaje sobre una cuña que gira; un solo acento naranja en el punto de posición). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/cumbre`) y avisa si dos widgets de la disposición se enciman o salen del cuadro.
- `gen_lavanda.py <carpeta>` (2026-12-03): **Lavanda**, rótulos sin paneles en lavanda y blanco, sin iconos (etiqueta Montserrat espaciada SOBRE cifras ligeras URW Gothic, que son tabulares; ruta lavanda con punto blanco, pendiente con barra fina que crece desde el centro, perfil en trazo fino, hora y temperatura apiladas abajo a la izquierda). Escribe `tema.json` y `widgets/` en `<carpeta>` (`temas/lavanda`) y avisa si dos widgets se enciman o salen del cuadro.

- `gen_mapas.py <carpeta> [id …]` (2026-12-04): los mapas que siguen, `mapa.svg` (cenital, rumbo arriba) y `mapa3d.svg` (inclinado, con la ruta en cinta y el fondo que se desvanece hacia el horizonte), a partir de un estilo por tema (`ESTILOS`: forma redonda, cuadrada o de esquinas suaves; colores de lo hecho, lo que falta, rejilla y aro). Sin ids hace los de Cumbre, Lavanda, Glaciar, Lima y Taller. Agrega a `tema.json` la etiqueta y una posición que no se encima, en un borde. **Después de volver a correr el generador de uno de esos temas, corre este.** Ideas visuales de las vitrinas de mapas de OVRLEY; el código y el dibujo son propios.
- `gen_serie.py <carpeta> [id …]` (2026-12-04): cinco temas completos de una misma familia (rótulo arriba, cifra a la derecha con la unidad, barra o medidor abajo), cada uno con su piel: **Pista** (tarjetas pizarra, franja azul), **Aurora** (vidrio con filo en degradado turquesa → violeta), **Papel** (fichas claras con serif, mapa claro), **Transmisión** (cajas negras inclinadas con pestaña roja) e **Hilo** (sin paneles, filetes de un hilo). Mide los textos con la fuente real (Pillow + fontconfig) para dar a cada widget su ancho; la columna derecha comparte ancho. Escribe también sus mapas (con `gen_mapas`) y avisa si algo se encima o sale del cuadro.

Después: `telemetria.py tema validar <id>` y `telemetria.py tema muestra <id>`. Si se edita el SVG a mano y luego se
vuelve a correr el generador, el cambio a mano se pierde.
