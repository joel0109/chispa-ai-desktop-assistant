<p align="right"><a href="README.md">English</a> · <b>Español</b></p>

# Chispa: un asistente inteligente que vive en tu escritorio

**Le hablas, mira tu pantalla y te explica, dibuja, recuerda y ordena. Y lo conviertes en el personaje que quieras.**

![Chispa en el escritorio: saluda, escucha, piensa, mira la pantalla y explica](docs/chispa.es.gif)

Chispa es un asistente de escritorio para Windows, gratuito y de código abierto, con cuerpo en 3D. No es otra pestaña de chat: flota al lado de tu trabajo, te oye, te contesta con voz y señala aquello de lo que habla. Funciona con **tu propia cuenta de Claude o de ChatGPT**, sin otra suscripción ni clave de API.

> **Es todo tuyo.** Añádele todas las funciones que quieras, personalízalo a tu gusto, ponle otra cara, otra voz y otro nombre.

## Un compañero, muchos oficios

| Te sirve de… | Pídele… | Qué recibes |
|---|---|---|
| **Profesor** | «Explica esta fórmula», «¿dónde está el error?» | Mira la ventana, explica paso a paso y dibuja encima de tu pantalla mientras habla |
| **Transcriptor** | «Anota en la bitácora que…», o rodea una imagen con el lazo | Tu dictado por escrito, y el texto o las tablas de cualquier imagen, listos para pegar en Excel |
| **Traductor** | Rodea un texto de la pantalla → *Traducir* | La traducción, sin copiar nada a otra página |
| **Secretario** | «Recuérdame mañana a las 8 enviar el informe», «resumen de hoy» | Recordatorios que se repiten, pomodoro, y tu agenda y correo sin leer de un vistazo (con Claude) |
| **Ilustrador** | «Hazme un diagrama del ciclo del agua», «haz un video corto de la gravedad» | Diagramas, animaciones MP4 cortas e ilustraciones, guardados en tu carpeta Imágenes |
| **Revisor** | Suéltale encima un PDF, Word, Excel, imagen o script | Resumen, cifras principales y valores dudosos. También compara dos revisiones de una tabla y comprueba si en una carpeta de entrega falta o cambió algo |
| **Ayudante del PC** | «Abre Excel», «modo concentrado», «ordena mis descargas» | Programas, carpetas, pestañas, volumen, música, capturas, estaciones de trabajo e historial del portapapeles. Antes de ordenar pregunta, y se puede deshacer |
| **Segundo par de ojos** | Nada: se da cuenta | Cuando sale una ventana de error, se ofrece a explicarla |

![Diagrama del ciclo del agua hecho por Chispa](docs/diagram.png)

<sub>Hecho por Chispa con la petición «Make a diagram of the water cycle to study».</sub>

## Conviértelo en quien quieras

![Chispa y nueve personajes de ejemplo](docs/personajes.es.png)

<sub>Chispa viene incluido. Los demás son ejemplos de lo que puedes pedir.</sub>

No hace falta saber de 3D ni de programación. Descarga el proyecto, abre la carpeta con Claude Code, Codex u otra IA que pueda leer y ejecutar archivos, y pégale esto:

```text
Lee AGENTS.md completo. Quiero que este asistente sea [describe tu personaje:
qué es, colores, qué lleva en las manos, cómo habla, cómo se llama].
Créalo en personajes/ sin tocar el resto del programa, respeta los límites
de peso de AGENTS.md y no termines hasta que verificar.py diga CUMPLE.
Enséñame las fotos después de la silueta y al final.
```

[AGENTS.md](AGENTS.md) le da a tu IA los parámetros con los que mantuvimos ligero a Chispa: vértices por pieza, cuadros por segundo en cada estado y lo que no debe usarse. `verificar.py` mide esos límites y saca una foto de cada estado, así que el resultado se comprueba.

¿Solo quieres otros colores? Copia `personajes/chispa/skins/_plantilla.json` con otro nombre y cambia los tonos. Se ve al guardar.

## Añádele las funciones que quieras

El personaje es solo el comienzo. El programa completo está abierto, así que pídele a tu IA lo que te falte:

```text
Lee AGENTS.md y README.es.md. Quiero que este asistente también [describe la función:
qué digo o qué pulso, qué debe hacer y qué debo ver].
Respeta la estructura y los límites de rendimiento, pruébalo y enséñamelo funcionando.
```

Algunas ideas: controlar las luces de tu casa, leer el calendario de tu equipo, hacerte preguntas antes de un examen, vigilar una carpeta, llevar tus hábitos, hablar en tu idioma. **Hazlo a tu gusto, es todo tuyo.**

## En qué se distingue

- **Tiene cuerpo.** Diez estados y seis gestos: de un vistazo sabes si escucha, piensa, mira tu pantalla o ya terminó.
- **Enseña, además de decir.** Dibuja flechas, recuadros y esquemas sobre tu pantalla real mientras habla.
- **Usas la IA que ya pagas.** Claude o ChatGPT, con tu propia sesión. No interviene la cuenta de nadie más.
- **Tu voz no sale de casa.** El habla se transcribe en tu PC. El audio del micrófono no se guarda ni se sube.
- **Es ligero.** Medido en nuestra PC: 224 MB de memoria y menos de 1 % de CPU en reposo. Dormido baja a 8 cuadros por segundo.
- **Pregunta antes de actuar.** La IA solo puede proponer acciones de una lista cerrada, y tú las apruebas con un botón.
- **Habla español e inglés**: voz, menús y órdenes.
- **Es tuyo.** Licencia MIT: cámbialo, ponle otro nombre y publica tu versión.

## Instalación

Hace falta Windows 10 u 11, [Python 3.12](https://www.python.org/downloads/) y una tarjeta gráfica con Direct3D 11.

Descárgalo (**Code → Download ZIP**), abre una terminal en la carpeta y ejecuta estas órdenes una por una. También puedes pedirle a tu IA: *«Instala esto siguiendo README.es.md».*

```powershell
py -3.12 -m venv venv
```
```powershell
venv\Scripts\python.exe -m pip install -r requirements.txt
```
```powershell
venv\Scripts\python.exe -X utf8 main.py
```

### Conecta tu cuenta

El proyecto no trae cuentas ni claves. Lo que preguntes se descuenta de tu propio plan.

| Tu cuenta | Instala | Inicia sesión |
|---|---|---|
| Claude | [Claude Code](https://claude.com/claude-code) | ejecuta `claude` una vez |
| ChatGPT | `npm install -g @openai/codex` | `codex login` |

Si tienes las dos, usa Claude. Para elegir ChatGPT, crea `config.local.json` con esto:

```json
{ "cerebro": { "motor": "chatgpt" } }
```

Con Claude la respuesta se oye mientras se escribe; con ChatGPT llega completa.

### Activa el dictado

Para hablarle hace falta el modelo de voz Whisper, que funciona en tu PC. Por escrito funciona sin él.

```powershell
venv\Scripts\python.exe -m pip install faster-whisper
```
```powershell
venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('small')"
```

### Uso

Clic en el **rostro** para hablar, en el **torso** para abrir el menú circular, y se arrastra desde el **yunque**. `Ctrl + |` lo cierra. Si no sabes qué decirle, pregúntale *«¿qué puedes hacer?»*

## Qué necesita cada función

| Función | Necesita |
|---|---|
| Personaje, menú, recordatorios, portapapeles, pizarra, unidades, comparar tablas | nada más |
| Respuestas, lectura de pantalla, traducción, diagramas y animaciones | tu cuenta de Claude o de ChatGPT |
| Resumen de agenda y correo | Claude, con los conectores de Google Calendar y Gmail en tu cuenta. Solo lee |
| Respuestas habladas | internet (voz gratuita de Edge), o tu clave de ElevenLabs: `venv\Scripts\python.exe voz\clave.py` |
| Dictado | `faster-whisper` y su modelo, en tu PC |
| Ilustraciones | internet. La descripción se envía a pollinations.ai |

## Ajustes

Pon en `config.local.json` lo que quieras cambiar de `config.json`. Ese archivo no se sube a git.

```json
{ "usuario": "Ana", "oficio": "arquitecta", "idioma": "es", "vocabulario": "Revit, fachada, alzado" }
```

`usuario` es cómo te llama, `oficio` a qué te dedicas e `idioma` es `es` o `en`; si no lo pones, sigue el de Windows. El menú circular se edita en `menus.json`.

| Orden | Qué hace |
|---|---|
| `main.py --demo` | recorre los estados y gestos |
| `main.py --medir` | mide cuadros por segundo, CPU y memoria |
| `verificar.py [personaje]` | comprueba un personaje y deja las fotos en `tmp/` |

## Privacidad

Tus capturas, archivos y preguntas van a Claude o a ChatGPT con tu propia cuenta. El texto que dice la voz va a Microsoft (Edge) o a ElevenLabs, según la que uses. Los recordatorios, la bitácora y los ajustes quedan en la carpeta del programa y están excluidos de git.

Los ganchos de `ganchos/` permiten contestar desde el asistente los permisos que pide Claude Code. Vienen apagados. Lee `ganchos/permisos.py` antes de activarlos.

## Límites actuales

- Solo Windows.
- Transcribe tu dictado y el texto de las imágenes. No transcribe archivos de audio ni de video.
- Entiende órdenes de voz en español y en inglés.
- Probado con respuestas reales de Claude. La vía de ChatGPT solo se comprobó contra un servidor simulado: si algo falla, [abre un issue](../../issues).

## Licencia

Código y personaje: [MIT](LICENSE). Las dependencias conservan la suya; PySide6 y edge-tts son LGPL. Chispa es un proyecto independiente, sin relación con Anthropic ni con OpenAI.

**¿Hiciste un personaje o le añadiste una función? Abre un issue y enséñalo. Queremos verlo.**
