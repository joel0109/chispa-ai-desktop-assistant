"""Memoria temporal de la conversación y frases que se resuelven sin consultar a Claude. No escribe nada en disco."""
import re

CIERRE = re.compile(r"^(?:(?:ya|bueno|listo|ok|gracias)[, ]+)*(?:terminamos|eso es todo|eso seria todo)(?:[, ]+(?:gracias|por ahora))*$")
TEMA = re.compile(r"^(?:(?:oye|bueno|mejor|ahora)[, ]+)*(?:cambia(?:mos|r)? de tema|otro tema)\b[ ,.:;]*(.*)$", re.S)
OLVIDA = re.compile(r"^(?:(?:oye|bueno|ya|mejor)[, ]+)*olvida (?:esto|eso|todo|lo anterior|la conversacion)$")
ORDINAL = {"primera": 1, "primer": 1, "primero": 1, "uno": 1, "1": 1, "segunda": 2, "segundo": 2, "dos": 2, "2": 2,
           "tercera": 3, "tercer": 3, "tercero": 3, "tres": 3, "3": 3,
           "first": 1, "one": 1, "second": 2, "two": 2, "third": 3, "three": 3}
ELIGE = re.compile(r"\b(?:la|el|opcion|alternativa|idea|the|option|number) (?:opcion |alternativa |idea |numero |option |number )?"
                   r"(primera|primero|primer|segunda|segundo|tercera|tercero|tercer|uno|dos|tres|first|second|third|one|two|three|[123])\b"
                   r"(?! (?:parte|vez|planta|nivel|hoja|lamina|pagina|hora|semana|dia|part|time|floor|sheet|page|hour|week|day))")
OPCION = re.compile(r"(?:^|(?<=[\s.;:]))(?:Opci[oó]n|Option) (\d)\s*[:.,]\s*(.+?)(?=\s*(?:Opci[oó]n|Option) \d\s*[:.,]|\n|$)", re.S)


class Hilo:
    def __init__(self):
        self.olvidar()

    def olvidar(self):
        self.vueltas, self.opciones, self.elegida, self.matiz = [], {}, 0, ""

    def dice_usuario(self, s, t):
        """Anota la frase y la opción elegida, si nombra una de las que hay."""
        self.vueltas = (self.vueltas + [("Usuario", t)])[-12:]
        m = ELIGE.search(s)
        if m and ORDINAL[m[1]] in self.opciones:
            self.elegida, self.matiz = ORDINAL[m[1]], t

    def dice_companero(self, t):
        self.vueltas = (self.vueltas + [("Compañero", t)])[-12:]
        o = {int(n): x.strip() for n, x in OPCION.findall(t)}
        if len(o) > 1:
            self.opciones, self.elegida, self.matiz = o, 0, ""

    def resumen(self):
        """Para retomar si el proceso de Claude tuvo que reiniciarse."""
        return "\n".join(f"{q}: {t[:500]}" for q, t in self.vueltas[-8:])
