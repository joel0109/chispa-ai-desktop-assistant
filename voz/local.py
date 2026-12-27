"""Voz del asistente en la tarjeta gráfica. Proceso aparte: se ejecuta con venv_voz.

Entra una línea JSON por pedido: {"id", "t"} dice un texto; {"para"} abandona ese pedido.
Sale {"lista": true} al terminar de cargar y luego {"id", "b"} (PCM de 16 bits en base64), {"id", "fin"} o {"id", "error"}.
"""
import base64
import ctypes
import json
import msvcrt
import os
import queue
import sys
import threading
import types
import warnings
from ctypes import wintypes
from pathlib import Path

for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[v] = "1"                                # el cálculo va en la tarjeta; los hilos de la CPU reservaban 0.5 GB
os.environ.setdefault("HF_HUB_OFFLINE", "1")          # los modelos ya están en el disco: no consulta la red
warnings.filterwarnings("ignore")
sale = os.fdopen(os.dup(1), "w", encoding="utf8", buffering=1)
os.dup2(2, 1)                                          # lo que impriman las bibliotecas no se mezcla con las respuestas
pedidos, fuera = queue.Queue(), set()


def lee():
    for l in sys.stdin:
        d = json.loads(l)
        if "para" in d:
            fuera.add(d["para"])
        else:
            pedidos.put(d)
    os._exit(0)                                        # el programa se cerró o la voz se duerme


cargando = threading.Event()


def vigila():
    """Permite cerrar mientras carga. Un hilo leyendo stdin en ese momento dejaría colgada la carga de las bibliotecas."""
    tubo = wintypes.HANDLE(msvcrt.get_osfhandle(0))
    while not cargando.wait(.3):
        if not ctypes.windll.kernel32.PeekNamedPipe(tubo, None, 0, None, None, None):
            os._exit(0)


threading.Thread(target=vigila, daemon=True).start()
from huggingface_hub import snapshot_download

A = json.loads(Path(__file__).with_name("voz.json").read_text(encoding="utf8"))["local"]
REF = str(Path(__file__).with_name(A["referencia"]))
MODELO = snapshot_download(A["modelo"], local_files_only=True)


def adelanta():
    """Lee los pesos del disco mientras cargan las bibliotecas: así ya están a mano cuando toca pasarlos a la tarjeta."""
    b = bytearray(8 << 20)
    for f in Path(MODELO).rglob("*.safetensors"):
        with f.open("rb", buffering=0) as a:
            while a.readinto(b):
                pass


threading.Thread(target=adelanta, daemon=True).start()


def hueco(nombre, **k):
    """Ocupa el sitio de un módulo que esta voz no usa y que tardaba en cargar."""
    sys.modules[nombre] = types.ModuleType(nombre)
    vars(sys.modules[nombre]).update(k)


sys.modules["sklearn"] = None                          # transformers lo toma como no instalado
hueco("transformers.model_debugging_utils", model_addition_debugger_context=None)
hueco("qwen_tts.core.tokenizer_25hz.modeling_qwen3_tts_tokenizer_v1", Qwen3TTSTokenizerV1Model=type("Qwen3TTSTokenizerV1Model", (), {}))
for v, k in {"d_fine": "DFineForObjectDetection", "deformable_detr": "DeformableDetrForObjectDetection DeformableDetrForSegmentation",
             "for_object_detection": "ForObjectDetection ForSegmentation", "grounding_dino": "GroundingDinoForObjectDetection",
             "rt_detr": "RTDetrForObjectDetection"}.items():                # solo sirven para entrenar modelos de visión
    hueco("transformers.loss.loss_" + v, **{x + "Loss": None for x in k.split()})
import numpy as np
import torch
from faster_qwen3_tts import FasterQwen3TTS, talker_graph


def mascaras(g, visible=None):
    """Las mismas máscaras que faster_qwen3_tts, de una vez. La biblioteca hacía 1024 llamadas y las repetía en la primera frase."""
    n = g.max_seq_len
    t = torch.ones(n, n, dtype=torch.bool, device=g.device).tril()
    if visible is not None:
        t = t & visible[0].bool()
    g.attn_mask_table = list(t[:, None, None, None, :].unbind(0))
    if g.attn_mask is None:
        g.attn_mask = g.attn_mask_table[0].clone()
    else:
        g.attn_mask.copy_(g.attn_mask_table[0])


talker_graph.TalkerGraph._build_attention_masks = mascaras


def decir(**k):
    sale.write(json.dumps(k) + "\n")


def trozos(t):
    tope = 36 + int(len(t) * 2.2)                      # 12 por segundo de voz: corta si el modelo se queda divagando
    for a, _, _ in m.generate_voice_clone_streaming(text=t, language="Spanish", ref_audio=REF, ref_text=A["texto"],
                                                    chunk_size=A["trozo"], max_new_tokens=tope, temperature=A["variacion"]):
        yield (np.clip(np.asarray(a, np.float32) * A["ganancia"], -1, 1) * 32767).astype("<i2").tobytes()


m = FasterQwen3TTS.from_pretrained(MODELO, max_seq_len=1024)   # 85 s por frase, incluida la muestra
for _ in trozos("Hola, ya estoy listo para ayudarte."):
    pass
torch.cuda.empty_cache()


def suelta():
    """Devuelve a Windows la RAM que no se está usando. Lo que haga falta vuelve solo al hablar."""
    ctypes.windll.kernel32.SetProcessWorkingSetSize(wintypes.HANDLE(-1), ctypes.c_size_t(-1), ctypes.c_size_t(-1))


suelta()
cargando.set()
threading.Thread(target=lee, daemon=True).start()
decir(lista=True)
callada = False
while True:
    try:
        d = pedidos.get(timeout=None if callada else 15)
    except queue.Empty:
        suelta()
        callada = True
        continue
    callada = False
    try:
        if d["id"] not in fuera:
            for b in trozos(d["t"]):
                if d["id"] in fuera:
                    break
                decir(id=d["id"], b=base64.b64encode(b).decode())
        decir(id=d["id"], fin=True)
    except Exception as e:
        decir(id=d["id"], error=str(e)[:200])
        os._exit(1)                                    # tras un fallo de la tarjeta el modelo no es fiable: se vuelve a cargar
    fuera.discard(d["id"])
