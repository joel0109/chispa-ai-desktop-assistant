<p align="right"><b>English</b> · <a href="README.es.md">Español</a></p>

# Chispa: an AI companion that lives on your Windows desktop

**You talk to it, it looks at your screen, and it explains, draws, reminds and tidies up. Then you turn it into any character you like.**

![Chispa on the desktop: greeting, listening, thinking, looking at the screen, explaining](docs/chispa.gif)

Chispa (Spanish for *spark*) is a free, open-source AI desktop assistant with a 3D body. It is not another chat tab: it floats next to your work, hears you, answers out loud and points at what it is talking about. It runs on **your own Claude or ChatGPT account**, with no extra subscription and no API key.

> **It's all yours.** Add every feature you want, customize it to your taste, give it another face, voice and name.

## One companion, many jobs

| It works as your… | Ask it… | What you get |
|---|---|---|
| **Teacher** | "Explain this formula", "Where is the error?" | It looks at the window, explains step by step and draws on top of your screen while it talks |
| **Transcriber** | "Add to the log that…", or circle a picture with the lasso | Your dictation in writing, and the text or tables of any image, ready to paste into Excel |
| **Translator** | Circle any text on screen → *Translate* | The translation, without copying anything into another site |
| **Secretary** | "Remind me tomorrow at 8 to send the report", "Today's summary" | Reminders that repeat, a pomodoro timer, and your calendar and unread email in one glance (with Claude) |
| **Illustrator** | "Make a diagram of the water cycle", "Make a short video about gravity" | Diagrams, short MP4 animations and illustrations, saved to your Pictures folder |
| **Reviewer** | Drop a PDF, Word, Excel, image or script on it | Summary, key figures and doubtful values. It also compares two revisions of a table and checks a delivery folder for missing or changed files |
| **PC helper** | "Open Excel", "Focus mode", "Tidy up my downloads" | Apps, folders, tabs, volume, music, screenshots, workspaces and clipboard history. Tidying asks first and can be undone |
| **Extra pair of eyes** | Nothing: it notices | When an error window pops up, it offers to explain it |

<table>
<tr>
<td width="42%"><img src="docs/chat.png" alt="Chispa explaining how to add up a column in Excel"></td>
<td><img src="docs/diagram.png" alt="Water cycle diagram drawn by Chispa"></td>
</tr>
<tr>
<td align="center"><sub>A real answer</sub></td>
<td align="center"><sub>Drawn by Chispa from: "Make a diagram of the water cycle to study"</sub></td>
</tr>
</table>

## Make it anyone

![Chispa and nine example characters: messenger fox, Monkey King, Baker Street detective, Merlin, the Count, Anubis, retro robot, astronaut cat, little dragon](docs/personajes.png)

<sub>Chispa is included. The others are examples of what you can ask for.</sub>

You don't need to know 3D or programming. Download the project, open the folder with Claude Code, Codex or any AI that can read and run files, and paste this:

```text
Read AGENTS.md completely. I want this assistant to be [describe your character:
what it is, colors, what it holds, how it talks, its name].
Create it in personajes/ without touching the rest of the program, respect the
weight limits in AGENTS.md and don't finish until verificar.py says CUMPLE.
Show me the pictures after the silhouette and again at the end. Answer in English.
```

[AGENTS.md](AGENTS.md) gives your AI the parameters we used to keep Chispa light: vertices per part, frames per second for each state, and what must not be used. `verificar.py` measures those limits and takes a picture of every state, so the result is checked, not guessed.

Only want new colors? Copy `personajes/chispa/skins/_plantilla.json` under another name and change the tones. You see it as soon as you save.

## Add any feature you want

The character is only the beginning. The whole program is open, so ask your AI for whatever you are missing:

```text
Read AGENTS.md and README.md. I want this assistant to also [describe the feature:
what I say or click, what it should do, what I should see].
Follow the structure and the performance limits, test it and show me it working.
```

Some ideas: control your smart lights, read your team's calendar, quiz you before an exam, watch a folder, track your habits, talk in your language. **Make it yours, it's all yours.**

## What makes it different

- **It has a body.** Ten states and six gestures: you can tell at a glance if it is listening, thinking, looking at your screen or done.
- **It shows, not just tells.** It draws arrows, boxes and small sketches over your real screen while it speaks.
- **You bring the AI you already pay for.** Claude or ChatGPT, with your own session. Nobody else's account is involved.
- **Your voice stays home.** Speech is transcribed on your PC. The microphone audio is not saved or uploaded.
- **It is light.** Measured on our PC: 224 MB of memory and under 1 % CPU at rest. It drops to 8 frames per second when it sleeps.
- **It asks before acting.** The AI can only propose actions from a closed list, and you approve them with a button.
- **It speaks English and Spanish**: voice, menus and commands.
- **It is yours.** MIT license: change it, rename it, publish your version.

## Install

You need Windows 10 or 11, [Python 3.12](https://www.python.org/downloads/) and a graphics card with Direct3D 11.

Download it (**Code → Download ZIP**), open a terminal in the folder and run these one by one. You can also ask your AI: *"Install this following README.md."*

```powershell
py -3.12 -m venv venv
```
```powershell
venv\Scripts\python.exe -m pip install -r requirements.txt
```
```powershell
venv\Scripts\python.exe -X utf8 main.py
```

### Connect your account

The project contains no accounts or keys. What you ask counts against your own plan.

| Your account | Install | Sign in |
|---|---|---|
| Claude | [Claude Code](https://claude.com/claude-code) | run `claude` once |
| ChatGPT | `npm install -g @openai/codex` | `codex login` |

If you have both, it uses Claude. To choose ChatGPT, create `config.local.json` with:

```json
{ "cerebro": { "motor": "chatgpt" } }
```

With Claude you hear the answer while it is being written; with ChatGPT it arrives complete.

### Turn on voice input

Talking to it needs the Whisper speech model, which runs on your PC. Typing works without it.

```powershell
venv\Scripts\python.exe -m pip install faster-whisper
```
```powershell
venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('small')"
```

### Use it

Click its **face** to talk, its **chest** to open the ring menu, and drag it by the **anvil**. `Ctrl + |` closes it. Not sure what to say? Ask *"What can you do?"*

## What each feature needs

| Feature | Needs |
|---|---|
| Character, menu, reminders, clipboard, whiteboard, unit converter, table comparison | nothing else |
| Answers, screen reading, translation, diagrams and animations | your Claude or ChatGPT account |
| Calendar and email summary | Claude, with the Google Calendar and Gmail connectors in your account. It only reads |
| Spoken answers | internet (free Edge voice), or your own ElevenLabs key: `venv\Scripts\python.exe voz\clave.py` |
| Voice input | `faster-whisper` and its model, on your PC |
| Illustrations | internet. The description is sent to pollinations.ai |

## Settings

Put what you want to change from `config.json` in `config.local.json`. That file is not uploaded to git.

```json
{ "usuario": "Anna", "oficio": "architect", "idioma": "en", "vocabulario": "Revit, facade, elevation" }
```

`usuario` is how it calls you, `oficio` is what you do, and `idioma` is `en` or `es`; if you leave it out, it follows Windows. The ring menu is edited in `menus.json`. The code and its comments are in Spanish.

| Command | What it does |
|---|---|
| `main.py --demo` | plays every state and gesture |
| `main.py --medir` | measures frames per second, CPU and memory |
| `verificar.py [character]` | checks a character and leaves its pictures in `tmp/` |

## Privacy

Your screenshots, files and questions go to Claude or ChatGPT under your own account. The text it speaks goes to Microsoft (Edge) or ElevenLabs, depending on the voice you use. Reminders, logs and settings stay in the program folder and are excluded from git.

The hooks in `ganchos/` let you answer Claude Code permission requests from the assistant. They are off by default. Read `ganchos/permisos.py` before turning them on.

## Current limits

- Windows only.
- It transcribes your dictation and the text in images. It does not transcribe audio or video files.
- Voice commands are understood in English and Spanish.
- Tested with real Claude answers. The ChatGPT route was only checked against a simulated server: if something fails, [open an issue](../../issues).

## License

Code and character: [MIT](LICENSE). Dependencies keep their own; PySide6 and edge-tts are LGPL. Chispa is an independent project, not affiliated with Anthropic or OpenAI.

**Made a character or added a feature? Open an issue and show it. We want to see it.**
