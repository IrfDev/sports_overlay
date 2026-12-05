# telemetria

Repositorio **privado y local de fry** (`~/telemetria`, sin remoto). Convierte los datos de Garmin en **instrumentos animados como secuencias PNG transparentes**, uno por instrumento y por clip, para ponerlos sobre los videos de la Osmo Action 5 Pro en FilmCraft o en DaVinci Resolve.

> Contiene nombres de clips, rutas de G: y actividades personales. **No subirlo a ningún repositorio público**: el vault `frai` lo es.

Diseño y decisiones: nota «Videos con telemetría de Garmin - propuesta» del vault `frai`. Contrato de los temas: [docs/TEMAS.md](docs/TEMAS.md).

## Cómo se usa

1. La tarjeta de la Osmo se copia a `G:\Videos Osmo Action 5 pro\…`. A1 lo hace solo cuando está instalado; si no, a mano.
2. En el tablero **Fitness → Videos** (`https://tele.irf.rocks/fitness/`):
   - «Armar», junto a una actividad que tiene clips;
   - o «Proyecto nuevo», para elegir clips, actividad (o automática), tema e instrumentos.
3. El servicio `telemetria` (systemd de usuario) lo procesa:
   - mide el desfase;
   - genera los PNG en `~/Videos/Telemetria/<proyecto>/<clip>/<instrumento>/`;
   - deja `manifest.json` y una vista previa con todo encima.
4. La vista previa se reproduce en el tablero.
5. Al terminar deja también `~/Videos/Telemetria/<proyecto>/<proyecto>.fcproj`, un proyecto de FilmCraft listo. Ver «Editores».

## Editores

**FilmCraft** (0.21, `.deb` en fry). Sin abrir la app: `telemetria/filmcraft.py` maneja su motor sin ventana (`filmcraft-cli … mcp`).

- `armar`: el servicio lo corre solo al terminar cada proyecto. Deja una carpeta con el original, una secuencia PNG por instrumento (a 29.97, como las importa FilmCraft) y una secuencia por clip: el clip en V1 y cada instrumento en su pista, colocado como en la vista previa. Si el proyecto giró la vista previa, el clip va girado y ajustado al cuadro.
- `colocar`: toma una edición del usuario (`.fcproj`), busca los clips que tienen telemetría y pone cada instrumento encima, alineado con el tramo usado de cada corte. Escribe `«<nombre> (telemetría).fcproj»` junto al original; el original no se toca. Con el proyecto abierto en FilmCraft, ciérralo antes o usa el resultado como proyecto nuevo.
- FilmCraft guarda las rutas de los medios **relativas al `.fcproj`**: si se mueve el archivo a otra carpeta, los medios quedan sin conexión (se reconectan con Link Media).
- Solo importa secuencias de imágenes a 23.976, 24, 25, 29.97, 30, 50, 59.94 o 60 cuadros por segundo. Un proyecto a «la del clip» (119.88) no tiene `.fcproj`.
- Sus exportaciones FCPXML/OTIO apuntan a un solo PNG por instrumento, no a la secuencia: no sirven para pasar la telemetría a Resolve.
- Prueba de integración (36 comprobaciones, cuadro exacto antes y después de cada cambio): `tests/verificar_filmcraft.py <proyecto>`.
- Cada tema, del SVG al PNG y del PNG a FilmCraft: `tests/verificar_temas_filmcraft.py` pinta 30 s de la carrera con cada tema (los 12 instrumentos), revisa los PNG (uno por cuadro, RGBA, tamaño, transparencia), los arma sobre el clip en FilmCraft y comprueba el cuadro exacto y que donde el PNG es transparente se vea el video intacto.

**DaVinci Resolve** (21.2.1 gratuito). En el gratuito los scripts solo corren **dentro** de Resolve (el acceso externo por Python, incluso con `-nogui`, es de Studio; comprobado el 2026-12-03).

- Instalar: `telemetria.py resolve instalar` copia el script al menú **Workspace › Scripts › Utility › Telemetria - importar**.
- Con un timeline que usa clips con telemetría: cada instrumento en su pista encima, alineado con cada corte (los cortes encimados abren otra pista), con `Scaling` sin redimensionar, Pan/Tilt/Zoom según el tema y la secuencia PNG a su frecuencia.
- Sin eso: arma un timeline «<clip> · telemetría» por clip del proyecto más reciente.
- Deja `~/Videos/Telemetria/resolve-informe.json` con lo pedido y lo que hizo Resolve (inicio, duración, propiedades).
- Probado con un Resolve simulado que solo acepta la API de la referencia oficial (`/opt/resolve/Developer/Scripting/DaVinciResolveScript.pyi`): `tests/test_resolve.py`. Falta la primera corrida en Resolve real.

Los videos nunca se suben ni se copian: se leen de G: (solo lectura).

## Comandos

```bash
cd ~/telemetria
.venv/bin/python telemetria.py catalogo                    # reescanear clips (G:), actividades y temas
.venv/bin/python telemetria.py clips --dia 2026-11-21      # clips y su actividad sugerida
.venv/bin/python telemetria.py actividades
.venv/bin/python telemetria.py desfase "Videos Osmo Action 5 pro/Misc/DJI_….MP4"
.venv/bin/python telemetria.py proyecto nuevo "Bici 21 nov" --clips "Videos Osmo Action 5 pro/Misc/DJI_….MP4" \
    --tema cinema --instrumentos velocidad,fc,altitud,distancia,ruta,tiempo --rotacion -90
.venv/bin/python telemetria.py proyecto procesar bici-21-nov  # sin esperar al servicio
.venv/bin/python telemetria.py proyectos
.venv/bin/python telemetria.py temas
.venv/bin/python telemetria.py tema nuevo montana --desde cinema --nombre "Montaña"
.venv/bin/python telemetria.py tema validar montana && .venv/bin/python telemetria.py tema muestra montana
.venv/bin/python telemetria.py resolve instalar           # copia el script al menú de Resolve
.venv/bin/python telemetria.py filmcraft armar bici-21-nov       # rehace el .fcproj de un proyecto
.venv/bin/python telemetria.py filmcraft colocar ~/Videos/Edicion.fcproj   # telemetría sobre una edición
.venv/bin/python telemetria.py filmcraft cuadro ~/Videos/Telemetria/bici-21-nov/bici-21-nov.fcproj --segundos 212 --salida cuadro.png
.venv/bin/python tests/verificar_filmcraft.py bici-21-nov  # FilmCraft muestra el cuadro exacto (en fry)
.venv/bin/python tests/verificar_temas_filmcraft.py --temas neon,lcd --muestras /tmp/m  # cada tema en FilmCraft
.venv/bin/python -m unittest discover -s tests            # pruebas
```

## Cómo sincroniza

- **Hora del clip:** `creation_time` del MP4, que en la Osmo está en UTC. El nombre `DJI_AAAAMMDDhhmmss` trae la hora local. Las dos coinciden con ±1 s, comprobado el 2026-12-02.
- **Actividad:** la que más se traslapa con el clip en `~/garmin-data/joined/index.csv`. Son los FIT unidos de garmin-auto, con la FC de la banda.
- **Desfase:** el reloj de Garmin menos el de la cámara.
  - Se calcula alineando los **inicios de las paradas**: el video se queda quieto y Garmin marca menos de 2.5 km/h o pausa.
  - Se acepta con 3 paradas o más que coinciden (MAD ≤ 4 s). Si no, se usa 0 s, el reloj de la cámara.
  - Se puede fijar a mano por proyecto.
  - No se usa la correlación de todo el clip: al arrancar, la velocidad del reloj tarda 14–27 s en subir, y eso la sesgaba a +14 s.
- **Tiempo absoluto:** el cuadro *i* es `inicio + desfase + i/fps`. Nunca se comprime.
- **Estado de cada cuadro:** antes, activo, pausa (cronómetro detenido en el FIT), sin datos o después. Lo que se ve en cada caso está en docs/TEMAS.md.
- **FPS de salida:** el del timeline. El predeterminado es 29.97, como el LRF. `clip` genera cuadro a cuadro, para cámara lenta.

## Piezas

| Archivo | Qué hace |
|---|---|
| `telemetria/clips.py` | ffprobe, nombre DJI, LRF, capítulos |
| `telemetria/garmin.py` | `index.csv` y FIT (fitdecode): registros, pausas, zonas de FC del reloj |
| `telemetria/sync.py` | coincidencia, desfase por paradas, muestras y estados por cuadro |
| `telemetria/metrics.py` | los 14 instrumentos y su formato |
| `telemetria/mapa.py` | mapas que siguen (`mapa`, `mapa3d`): ruta en metros, rumbo suavizado y cámaras 2D/3D |
| `telemetria/themes.py` | carga, validación y creación de temas |
| `telemetria/render.py` | `data-tm` → SVG por cuadro → PNG; librsvg y cairo por ctypes, sin sudo; enlaces duros para cuadros repetidos |
| `telemetria/pipeline.py` | catálogo, proyectos, manifiesto y vista previa (ffmpeg sobre el LRF) |
| `telemetria/muestras.py` | actividad sintética y hoja de muestra de un tema |
| `telemetria/filmcraft.py` | proyecto `.fcproj` por proyecto (`armar`) y telemetría sobre una edición (`colocar`) |
| `resolve/Telemetria - importar.py` | script del menú de Resolve |
| `sistema/telemetria.service` | servicio de usuario |

## Servicio

```bash
cp ~/telemetria/sistema/telemetria.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now telemetria
journalctl --user -u telemetria -f
```

- Rehace el catálogo cada 30 min, o al crear `datos/solicitudes/catalogo`.
- Cada 10 s procesa los proyectos nuevos o cambiados, y los que tienen las marcas `reintentar` o `borrar`.
- Corre con `Nice=10`, entrada/salida en `idle` y 12 procesos de render.

El tablero monta `datos/` (escritura solo al confirmar un proyecto) y `~/Videos/Telemetria` (solo lectura).
