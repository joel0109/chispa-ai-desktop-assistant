# Guía para la IA que configure este asistente

*English: this guide is written in Spanish, but it applies in any language. Read it completely, follow every limit in it, and talk to the person in their own language.*

Lee este archivo completo antes de cambiar algo. La persona que te lo pide quiere su propio personaje sobre esta base. Tu trabajo es crear ese personaje sin tocar el programa y sin pasar los límites de peso, para que siga corriendo ligero en el escritorio.

## Qué preguntar antes de empezar

1. Qué personaje quiere: forma, colores, objetos que lleva y dos o tres rasgos que no pueden faltar. Si tiene un dibujo o una foto de referencia, pídelo.
2. Cómo se llama y cómo habla (el nombre es la palabra que lo activa por voz).
3. Con qué cuenta va a conversar, Claude o ChatGPT (`cerebro.motor` en `config.local.json`). Usa la sesión que esa persona ya tenga en Claude Code o en Codex; nunca le pidas claves.
4. Cómo quiere que lo trate y a qué se dedica (`usuario` y `oficio`).

Con eso basta. Lo demás decídelo tú y muéstralo con las fotos del verificador. Si pide un personaje de una película, un juego o una marca, dile que publicarlo puede requerir permiso del dueño.

## Qué nivel de cambio hace falta

| Quiere | Qué se toca | Trabajo |
|---|---|---|
| Otros colores | un archivo en `personajes/chispa/skins/` | minutos |
| Otro nombre, trato o voz | `personaje.json`, `config.local.json`, `voz/voz.json` | minutos |
| Otro sombrero, herramienta o detalle | copia del personaje, una o dos piezas en `generar.py` | una sesión |
| Otro personaje | copia del personaje, `generar.py`, `Cuerpo.qml` y `cara.frag` | varias sesiones |

## Cómo está organizado

```
main.py, asistente.py     ventana, reloj, clics, voz y órdenes. No cambian de un personaje a otro
config.json               ajustes de fábrica; los de la persona van en config.local.json (no se sube a git)
cuerpo/malla.py           mallador común: campos de distancia, ruido, redes de superficie, escritura de piezas
cuerpo/pieza_forja.py     carga las piezas y aplica los colores de la skin
personajes/<id>/          todo lo que define a un personaje
    personaje.json        nombre, palabras que lo activan, carácter y zonas de clic
    generar.py            forma y color de cada pieza
    piezas/*.bin          mallas generadas
    materiales.json       tonos de cada pieza, para que las skins puedan cambiarlos
    Cuerpo.qml            escena, poses, gestos y animación
    sombras/              sombreadores (piel, tinta, cara, llama, efectos)
    skins/*.json          colores
cerebro/motor.py          abre Claude Code o Codex con la sesión de la persona
verificar.py              comprueba un personaje y deja una hoja de fotos
```

## Solo colores

Copia `personajes/chispa/skins/_plantilla.json` con otro nombre, por ejemplo `skins/noche.json`. Con el programa abierto, el cambio se ve al guardar. Los archivos que empiezan con `_` no se cargan.

| Campo | Qué pinta |
|---|---|
| `colores` | cada material: `pelaje`, `cuernos`, `orejas`, `nariz`, `cuero`, `guantes`, `pantalon`, `adornos`, `acero`, `yunque`, `roca`. El que no pongas queda como en la clásica |
| `ojos`, `hocico` | iris y mofletes |
| `brasa` | tres tonos del fuego, de oscuro a claro |
| `aro` | dos tonos del menú circular |
| `luz` | color de la llama, los paneles y los brillos |
| `emblema` | `true` muestra la runa del pecho y del martillo |
| `dichos` | cómo se pide por voz: «ponte la skin noche» |

El color se cambia por vértice y se conserva la claridad original, así que el sombreado pintado no se pierde.

## Un personaje nuevo

1. Copia `personajes/chispa` a `personajes/<id>` y pon `"personaje": "<id>"` en `config.local.json`.
2. Cambia `personaje.json`.
3. Cambia las piezas en `generar.py` y genera solo la que cambiaste: `venv/Scripts/python.exe -X utf8 personajes/<id>/generar.py cabeza`.
4. Ajusta en `Cuerpo.qml` el esqueleto, las poses y los gestos.
5. Ejecuta `venv/Scripts/python.exe -X utf8 verificar.py <id>`, abre la hoja de fotos de `tmp/` y corrige. Repite hasta que diga `CUMPLE` y las fotos se parezcan a lo que pidió la persona.
6. Mide con `venv/Scripts/python.exe -X utf8 main.py --medir`.

Trabaja en este orden: silueta con pocas piezas y sin detalle, proporciones, poses, cara, y al final textura y color. Enseña las fotos a la persona después de la silueta y otra vez después de la cara. Corregir la silueta al final obliga a rehacer lo demás.

### Forma

Cada pieza es una función `f(p)` que devuelve la distancia con signo a la superficie, y otra `color(p, n)` que devuelve color y brillo metálico. En `PIEZAS` va una línea por pieza: función, caja que la contiene, color y tamaño de celda `h`.

- Ejes: x a la derecha de quien mira, y hacia arriba, z hacia quien mira. 300 unidades son el ancho de la ventana.
- El origen de cada pieza es su articulación, para que gire desde ahí.
- Las piezas repetidas (cuernos, orejas, manos) se generan una vez y se reflejan en el QML con `espejo`.
- `une(a, b, k)` funde dos formas con un radio `k`; `corta` quita; `mechones` pone pelo; `elip`, `caja`, `tubo`, `cono` y `poli` son las formas básicas.
- El alfa del color es el calor de la brasa: 0 frío, 1 encendido.
- Si cambias los tonos de una pieza, ponlos en `materiales.json` para que las skins la sigan pintando.

A 170 píxeles solo se leen formas grandes. Exagera la cabeza, las manos y los objetos, y deja el detalle fino para el color.

### Contrato con el programa

`Cuerpo.qml` debe tener estos nombres. El programa los usa sin comprobar; `verificar.py` avisa si falta uno.

| Propiedad | Uso |
|---|---|
| `estado` | `quieta`, `escucha`, `piensa`, `escanea`, `trabaja`, `habla`, `exito`, `error`, `absorbe`, `duerme` |
| `skin` | clave de la skin |
| `nivel` | volumen de la voz o del micrófono, 0 a 1 |
| `mira` | hacia dónde está el cursor |
| `cerca` | cursor encima |
| `carga`, `bateria` | uso de CPU y batería del equipo, 0 a 1 |
| `avance` | cronómetro, 0 a 1; −1 sin cronómetro |
| `luz` | color de los paneles |
| `gestoActual`, `sigGesto` | gesto en curso y segundos hasta el siguiente |
| `vivo` | verdadero solo si algo se está moviendo |

Funciones: `paso(dt)` avanza la animación, `gesto(nombre)` (`saluda`, `curioso`, `revisa`, `guino`, `estira`, `rebota`) y `arrastrar(vx, vy)`.

Las `zonas` de `personaje.json` van en fracciones de la ventana, con `x`, `y` en el centro de cada zona. `rostro` conversa, `torso` abre el menú circular y `agarre` mueve la ventana. Hace falta al menos una de cada una.

## Límites para que siga ligero

Chispa cumple estos valores y `verificar.py` los comprueba.

| Parámetro | Límite | Si te pasas |
|---|---|---|
| Vértices por pieza | 45 000 | sube `h` en `PIEZAS` |
| Vértices en total | 320 000 | sube `h` en las piezas grandes: 0.8 a 1.0 |
| Peso de las mallas | 25 MB | igual |
| `paso(dt)` | 2 ms por cuadro | mueve cálculo a los sombreadores |
| Tamaño de celda `h` | 0.5 a 0.65 en cara, dedos y adornos; 0.8 a 1.0 en cuerpo y objetos | |
| Cuadros por segundo | 60 en movimiento, 30 quieto, 8 dormido | revisa `vivo` |

Reglas que hacen posibles esos valores:

- **Un solo reloj.** `main.py` llama `paso(dt)`. No uses `Timer`, `NumberAnimation` ni `Behavior` en el cuerpo: cada uno obliga a redibujar aunque el personaje esté quieto.
- **`vivo` falso en reposo.** Si queda en verdadero, el programa no baja de 60 cuadros por segundo.
- **Sin luces, sombras ni mapas de Qt Quick 3D.** La luz, la oclusión y la tinta están en el color de los vértices y en los sombreadores, con `CustomMaterial.Unshaded`.
- **Sin texturas ni imágenes.** El color va por vértice.
- **El trazo de tinta es la misma malla** dibujada al revés y engordada. No generes otra.
- **Los efectos** (ondas, nube, chispas, estrellas) van en un solo plano, `efectos.frag`. No agregues partículas.
- **Nada se calcula al arrancar.** Las mallas se generan una vez y se leen del disco.
- **Micrófono y Whisper** se cargan al usarlos y se descargan tras `ahorro_min` minutos.

## Una función nueva

Si la persona pide una función y no un personaje, aquí sí puedes cambiar el programa. Lee primero cómo está hecha la más parecida.

- Las órdenes habladas o escritas se reconocen en `orden_local` de `asistente.py` y en `rutinas.py`; su forma inglesa va en `idioma.py`. Lo que hacen va en un archivo de `acciones/`.
- Lo que tarde se ejecuta con `en_hilo`, para no detener la animación. No agregues otro reloj ni procesos que queden trabajando en reposo.
- Lo que borre, envíe o mueva algo pasa antes por `confirmar`.
- Las claves van en el Administrador de credenciales de Windows, nunca en un archivo.
- Al terminar, pruébala en la aplicación abierta y ejecuta `main.py --medir`: en reposo, 30 cuadros por segundo y 8 dormido.

## Idioma del programa

El código escribe sus textos en español y `idioma.py` los pasa al inglés con `idiomas/en.json`. Si agregas o cambias un texto que ve la persona, añade su traducción ahí, con `{}` donde va un dato. En `personaje.json`, pon en `escucha` las palabras que activan al personaje en los dos idiomas. El ajuste `idioma` (`es` o `en`) manda sobre el idioma de Windows.

## Lo que no debes hacer

- Cambiar `main.py`, `asistente.py` o `cuerpo/` para acomodar un personaje (para una función nueva, sí). Si falta algo en la base, dilo.
- Escribir claves o contraseñas en archivos. La de ElevenLabs va en el Administrador de credenciales de Windows, y la pone la persona con `voz/clave.py`.
- Activar `permisos` ni instalar los ganchos de `ganchos/` sin que la persona lo pida: responden permisos de Claude Code.
- Decir que terminaste sin haber ejecutado `verificar.py` y mirado las fotos.
