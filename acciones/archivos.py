"""Lee los archivos que se sueltan sobre el robot. Nunca modifica el original."""
import csv
import io
import re
import zipfile
from pathlib import Path

LIMITE = 60_000                     # caracteres que se envían como máximo


def _png(im, lado=2200) -> bytes:
    im = im.convert("RGB")
    im.thumbnail((lado, lado))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def tabla(p: Path) -> str:
    """Primera hoja o CSV como texto separado por tabuladores."""
    if p.suffix.lower() == ".csv":
        crudo = p.read_bytes()
        try:
            t = crudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = crudo.decode("cp1252", "replace")
        try:
            dialecto = csv.Sniffer().sniff(t[:4000], ",;\t|")
        except csv.Error:
            dialecto = csv.excel
        return "\n".join("\t".join(f) for f in csv.reader(io.StringIO(t), dialecto))
    return _excel(p, solo_primera=True)


def _excel(p: Path, solo_primera=False) -> str:
    import openpyxl
    lib = openpyxl.load_workbook(p, read_only=True, data_only=True)
    sale, n = [], 0
    for h in lib.worksheets[:1] if solo_primera else lib.worksheets:
        if not solo_primera:
            sale.append(f"[Hoja {h.title}]")
        for f in h.iter_rows(values_only=True):
            if any(c is not None for c in f):
                l = "\t".join("" if c is None else str(c) for c in f).rstrip("\t")
                sale.append(l)
                n += len(l)
            if n > LIMITE and not solo_primera:
                break
    lib.close()
    return "\n".join(sale)


def leer(p: Path) -> tuple[str, bytes | None]:
    """Texto e imagen del archivo. Un PDF escaneado se entrega como imagen de su primera página."""
    e = p.suffix.lower()
    if e in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        from PIL import Image
        with Image.open(p) as im:
            return "", _png(im)
    if e == ".pdf":
        d, t = _pdf(p), ""
        for i in range(d.pageCount()):
            t += f"\n[Página {i + 1}]\n" + d.getAllText(i).text()
            if len(t) > LIMITE:
                break
        pobre = len(re.sub(r"\[Página \d+\]|\s", "", t)) < 80
        return (t, pagina(p)) if pobre else (t[:LIMITE], None)
    if e in (".xlsx", ".xlsm"):
        return _excel(p)[:LIMITE], None
    if e == ".csv":
        return tabla(p)[:LIMITE], None
    if e == ".docx":
        with zipfile.ZipFile(p) as z:
            x = z.read("word/document.xml").decode("utf8")
        x = re.sub(r"</w:p>", "\n", re.sub(r"<w:tab/>|</w:tc>", "\t", x))
        import html
        return html.unescape(re.sub(r"<[^>]+>", "", x))[:LIMITE], None
    crudo = p.read_bytes()[:LIMITE * 2]
    try:
        return crudo.decode("utf-8-sig")[:LIMITE], None
    except UnicodeDecodeError:
        return crudo.decode("cp1252", "replace")[:LIMITE], None


def _pdf(p: Path):
    from PySide6.QtPdf import QPdfDocument
    d = QPdfDocument()
    if (e := d.load(str(p))) != QPdfDocument.Error.None_:
        raise ValueError(f"no se pudo abrir el PDF ({e.name})")
    return d


def pagina(p: Path, n=0) -> bytes:
    """Una página de PDF como imagen PNG, para láminas."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter
    d = _pdf(p)
    r = d.pagePointSize(n)
    im = d.render(n, (r * min(4, 2200 / max(r.width(), r.height()))).toSize())
    hoja = QImage(im.size(), QImage.Format.Format_RGB32)
    hoja.fill(Qt.GlobalColor.white)
    q = QPainter(hoja)
    q.drawImage(0, 0, im)
    q.end()
    b = QBuffer()
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    hoja.save(b, "PNG")
    return bytes(b.data())


def a_pdf(p: Path) -> Path:
    from PIL import Image
    d, i = p.with_suffix(".pdf"), 2
    while d.exists():
        d = p.with_name(f"{p.stem} ({i}).pdf")
        i += 1
    with Image.open(p) as im:
        im.convert("RGB").save(d, "PDF", resolution=150)
    return d
