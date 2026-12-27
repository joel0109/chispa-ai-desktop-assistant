"""Lista cerrada de lo que puede hacer el compañero. `menus.json`, la voz y las propuestas de Claude solo nombran estos identificadores.

Cada función recibe el asistente y sus parámetros ya comprobados. No hay entrada para líneas de comando.
"""
from dataclasses import dataclass, field

from acciones import contexto

ICONOS = {
    "voice": "\uE720", "eye": "\uE7B3", "window_tools": "\uEC7A", "stations": "\uF0E2", "clipboard": "\uF0E3", "claude": "\uE756", "pc": "\uE9E9", "palette": "\uE790",
    "cad": "\uECC6", "table": "\uE80A", "document": "\uE8A5", "code": "\uE943", "write": "\uE932", "mute": "\uE74F", "note": "\uE70B", "search": "\uE721",
    "translate": "\uE774", "copy": "\uE8C8", "zoom": "\uE8A3", "pen": "\uEE56", "volume_up": "\uE995", "volume_down": "\uE993", "play": "\uE768", "next": "\uE893",
    "timer": "\uE916", "camera": "\uE722", "folder": "\uE8B7", "history": "\uE81C", "text": "\uE8D2", "calculator": "\uE8EF", "snippet": "\uE8FD", "status": "\uE9D9",
    "orders": "\uE9D5", "day": "\uE787", "chat": "\uE8BD", "send": "\uE724", "size": "\uE740", "sound": "\uE767", "settings": "\uE713", "sleep": "\uE708",
    "warning": "\uE7BA", "keyboard": "\uE765", "bug": "\uEBE8", "video": "\uE714", "work": "\uE821", "focus": "\uE7C4", "undo": "\uE7A7", "tab": "\uE8A9",
}


def texto(maximo=200):
    def f(v):
        if not isinstance(v, str) or not v.strip() or len(v) > maximo:
            return f"debe ser un texto de 1 a {maximo} caracteres"
    return f


def entero(a, b):
    def f(v):
        if isinstance(v, bool) or not isinstance(v, int) or not a <= v <= b:
            return f"debe ser un número entero entre {a} y {b}"
    return f


def uno_de(*op):
    def f(v):
        if v not in op:
            return "debe ser uno de: " + ", ".join(op)
    return f


@dataclass
class Accion:
    rotulo: str
    icono: str
    f: object = None
    params: dict = field(default_factory=dict)
    sigue: bool = False                    # el aro queda abierto para repetir
    lista: object = None                   # en lugar de ejecutar, da las opciones del siguiente nivel: [(rótulo, icono, función)]


R: dict[str, Accion] = {
    # voz
    "listen": Accion("Hablar", "voice", lambda a: a.escuchar()),
    "write": Accion("Escribir", "write", lambda a: a.escribir()),
    "hush": Accion("Callar", "mute", lambda a: a.callar_voz()),
    # ojo
    "lasso_explain": Accion("Explicar", "search", lambda a: a.lazo("explicar")),
    "lasso_translate": Accion("Traducir", "translate", lambda a: a.lazo("traducir")),
    "lasso_copy": Accion("Copiar texto", "copy", lambda a: a.lazo("copiar")),
    "look_window": Accion("Mirar ventana", "eye", lambda a: a.mirar("Mira la ventana y dime lo más útil que ves ahora: un error, un dato raro o el siguiente paso.")),
    "zoom": Accion("Zoom", "zoom", lambda a, pct=200: a.pantalla.zoom(pct), {"pct": entero(100, 800)}),
    "draw": Accion("Dibujar", "pen", lambda a: a.pantalla.pizarra()),
    # portapapeles
    "clipboard_history": Accion("Historial", "history", lista=lambda a: a.porta.opciones()),
    "paste_clean": Accion("Pegar limpio", "text", lambda a: a.pegar_limpio()),
    "unit_converter": Accion("Unidades", "calculator", lambda a: a.escribir("210 kg/cm2 a MPa", a._unidades)),
    "snippets": Accion("Fragmentos", "snippet", lista=lambda a: a.porta.fragmentos()),
    "note": Accion("Nota", "note", lambda a: a.nota("")),
    # estaciones
    "station": Accion("Estación", "stations", lambda a, id: a.modo(id), {"id": texto(40)}),
    # el día
    "my_day": Accion("Mi día", "day", lambda a: a.dia()),
    "morning": Accion("Resumen de hoy", "day", lambda a: a.rut.resumen()),
    "reminders": Accion("Recordatorios", "timer", lambda a: a.rut.lista()),
    "site_log": Accion("Bitácora de obra", "work", lambda a: a.rut.bitacora()),
    "compare_tables": Accion("Comparar tablas", "table", lambda a: a.rut.pide_tablas()),
    "check_delivery": Accion("Comprobar entrega", "folder", lambda a: a.rut.pide_entrega()),
    "help": Accion("Qué puedo hacer", "search", lambda a: a.rut.ayuda()),
    # equipo
    "volume": Accion("Volumen", "sound", lambda a, step: a.volumen_aro(step), {"step": uno_de("subir", "bajar", "silenciar")}, sigue=True),
    "media": Accion("Reproducir", "play", lambda a, key="pausa": a.ejecutar("medios", key), {"key": uno_de("pausa", "siguiente", "anterior")}),
    "pomodoro": Accion("Pomodoro", "timer", lambda a, minutes=0: a.pomodoro(str(minutes) if minutes else ""), {"minutes": entero(1, 180)}),
    "capture": Accion("Captura", "camera", lambda a: a.lazo("captura")),
    "show": Accion("Proyectar", "video", lambda a: a.escribir("Vídeo, imagen o PDF que quieres ver", lambda t: a.mostrar(t))),
    "sort_downloads": Accion("Descargas", "folder", lambda a: a.descargas()),
    "go_tab": Accion("Ir a pestaña", "tab", lambda a: a.escribir("Nombre de la pestaña o ventana", lambda t: a.ir_a(t))),
    # taller
    "skins": Accion("Trajes", "palette", lista=lambda a: [(n, "palette", lambda k=k: a.ejecutar("skin", k)) for k, n in a.c.SKINS.items()]),
    "scale": Accion("Tamaño", "size", lambda a, size: a.c.escalar(size), {"size": uno_de("S", "M", "L")}, sigue=False),
    "toggle_voice": Accion("Voz sí/no", "sound", lambda a: a.alternar("mudo_voz", "La voz")),
    "toggle_sfx": Accion("Sonidos sí/no", "mute", lambda a: a.alternar("mudo_son", "Los sonidos")),
    "edit_menu": Accion("Editar menú", "settings", lambda a: a.editar_menus()),
    "sleep": Accion("Dormir", "sleep", lambda a: a.dormir()),
}
for _id, (_ic, _rot, _tipo, _dato) in contexto.ACCIONES.items():
    R[_id] = Accion(_rot, _ic, lambda a, t=_tipo, d=_dato: a.de_contexto(t, d))
