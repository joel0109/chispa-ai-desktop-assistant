"""Qué ofrece la runa CONTEXTO según el programa en uso, y qué se puede hacer con cada tipo de archivo.

Cada opción: (icono, rótulo, tipo, dato). Tipos: ver = captura de la ventana + pregunta;
sel = texto seleccionado + pregunta; local = función propia, sin enviar nada.
"""
import re

from idioma import tr

ACCIONES = {
    "copy_clean_table": ("table", "Tabla limpia", "local", "tabla"),
    "check_formula": ("status", "Revisar fórmula", "ver", "Revisa las fórmulas, totales, unidades y consistencia de lo que se ve. Di primero si hay algo mal y dónde; si no ves errores, dilo."),
    "summarize_sheet": ("snippet", "Resumir hoja", "ver", "Resume qué contiene lo que se ve de esta hoja, con sus totales o valores extremos."),
    "improve_text": ("write", "Mejorar texto", "sel", "Mejora la redacción de este texto técnico sin cambiar datos ni cifras. Entrega solo el texto corregido."),
    "explain_error": ("warning", "Explicar aviso", "ver", "Explica el error, advertencia o mensaje que aparece en la ventana, su causa más probable y el siguiente paso."),
    "review_view": ("status", "Revisar vista", "ver", "Revisa lo que se ve como lo haría un revisor: rótulos encimados, cotas o unidades dudosas, valores fuera de rango. Señala solo lo que se ve."),
    "shortcuts": ("keyboard", "Atajos", "ver", "Según lo que está haciendo en este programa, dame los tres atajos o comandos que más le sirven ahora."),
    "review_note": ("note", "Nota de revisión", "local", "nota"),
    "summarize": ("snippet", "Resumir", "ver", "Resume lo que se ve en tres frases."),
    "translate_es": ("translate", "Traducir", "sel", tr("Traduce este texto al español; si ya está en español, al inglés. Entrega solo la traducción.")),
    "extract_numbers": ("table", "Cifras clave", "ver", "Extrae las cifras principales que se ven, con su unidad y a qué corresponden, en una tabla separada por tabuladores."),
    "copy_snippet": ("copy", "Copia limpia", "local", "limpio"),
    "explain_traceback": ("bug", "Explicar error", "ver", "Explica el error que se ve, su causa más probable y cómo corregirlo, con la línea exacta."),
    "review_code": ("code", "Revisar código", "sel", "Revisa este código: di los fallos reales primero y propone el cambio mínimo."),
    "lint_hint": ("text", "Formatear", "sel", "Devuelve este código con el formato corregido, sin cambiar lo que hace. Entrega solo el código."),
}
GRUPOS = [                               # identificador del hijo de CONTEXTO en menus.json, programas
    ("excel", r"excel|winword|winproj|powerpnt|soffice"),
    ("cad", r"acad|etabs|sap2000|safe|mathcad|geo5|idea|ramconn|revit"),
    ("python", r"code|pycharm|windowsterminal|powershell|cmd\.exe|python|notepad\+\+|spyder"),
    ("pdf", r"chrome|msedge|firefox|brave|acrobat|acrord|sumatra|foxit|notepad"),
]
# Frases que se le pueden decir y botones, por grupo. La primera y la segunda se dicen en voz alta.
AYUDA = {
    "cad": (["explica este aviso", "revisa lo que ves en la ventana", "señálame dónde está el error", "210 kg/cm2 a MPa", "qué atajo me sirve aquí"], ["explain_error", "review_view", "shortcuts", "review_note"]),
    "excel": (["revisa si los totales cuadran", "resume esta hoja", "explica esta fórmula", "18 t-m a kN-m"], ["check_formula", "summarize_sheet", "copy_clean_table", "improve_text"]),
    "pdf": (["resume lo que se ve", "saca las cifras principales", "qué dice esta tabla", "llévame a la pestaña del correo"], ["summarize", "extract_numbers", "translate_es", "copy_snippet"]),
    "python": (["explica este error", "qué hace este código", "cómo lo corrijo"], ["explain_traceback", "review_code", "lint_hint", "copy_snippet"]),
    "": (["resumen de hoy", "recuérdame llamar a la planta a las 3", "abre Excel", "muéstrame el último plano"], []),
}
SIEMPRE = ["recuérdame en 20 minutos…", "bitácora de (proyecto)", "anota en la bitácora que…", "resumen de hoy", "haz zoom", "abre la pizarra", "toma una captura", "hazme un diagrama de…", "genera una imagen de…", "haz un video corto de…", "compara dos tablas", "comprueba la entrega"]
# Ctrl+C solo donde copia; en una terminal interrumpe y en CAD copia objetos.
COPIA = re.compile(r"excel|winword|winproj|powerpnt|soffice|chrome|msedge|firefox|brave|acrobat|acrord|sumatra|foxit|notepad|code|pycharm|spyder")


def grupo(exe: str) -> str:
    return next((n for n, patron in GRUPOS if re.search(patron, exe or "")), "")


def para_archivo(ext: str):
    """Opciones al soltar un archivo. Tipos: preguntar (envía el contenido a Claude) o local."""
    if ext == ".pdf":
        return [("Resumir", "preguntar", "Resume este documento: de qué trata, qué decide o pide, y sus cifras principales."),
                ("Extraer tablas", "preguntar", "Extrae las tablas como texto separado por tabuladores, sin inventar celdas ilegibles."),
                ("Ver como plano", "plano", "Inspecciona esta lámina: qué es, escala, rótulos encimados o ilegibles, cotas o unidades dudosas. Señala solo lo que se ve.")]
    if ext in (".xlsx", ".xlsm", ".csv"):
        return [("Resumir", "preguntar", "Resume qué contiene esta hoja y sus totales o valores extremos."),
                ("Revisar", "preguntar", "Busca inconsistencias: totales que no suman, unidades mezcladas, valores fuera de rango, celdas vacías donde no toca."),
                ("Copiar tabla", "tabla", ""), ("Comparar con otra", "comparar", "")]
    if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        return [("Inspeccionar", "preguntar", "Inspecciona esta imagen o lámina y di lo importante; señala errores o valores dudosos que se vean."),
                ("Sacar texto", "preguntar", "Transcribe el texto y las tablas de la imagen; tablas separadas por tabuladores."),
                ("Pasar a PDF", "pdf", "")]
    if ext in (".py", ".js", ".ps1", ".lsp", ".json", ".bat"):
        return [("Revisar", "preguntar", "Revisa este script: fallos reales primero, con su línea, y el cambio mínimo."),
                ("Qué hace", "preguntar", "Explica en tres frases qué hace este script y qué archivos o programas toca.")]
    if ext in (".txt", ".md", ".docx", ".log"):
        return [("Resumir", "preguntar", "Resume este texto en tres frases con sus cifras principales."),
                ("Mejorar", "preguntar", "Mejora la redacción sin cambiar datos. Entrega solo el texto corregido."),
                ("Traducir", "preguntar", tr("Traduce al español; si ya está en español, al inglés."))]
    return []
