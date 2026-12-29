"""Bounded local extraction and verified document creation."""
import csv
import hashlib
import io
import re
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

from .core import Problem, check

READ = {".docx",".xlsx",".txt",".md",".csv",".pdf"}
WRITE = READ - {".pdf"}
READ.add(".pptx")
IMAGES = {".png",".jpg",".jpeg",".bmp",".webp"}
GROUPS = {"Documents": READ, "Pictures": IMAGES, "Audio": {".mp3",".wav",".flac",".m4a"},
          "Video": {".mp4",".mkv",".webm",".mov"}}
ALLOWED = set.union(*GROUPS.values())
LIMIT = 32000


def digest(path, stop):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for part in iter(lambda: src.read(1024*512), b""):
            check(stop)
            h.update(part)
    return h.digest()


def publish(path, data, stop):
    """Exclusive create, never replace. Retain an uncertain output for manual review."""
    check(stop)
    with path.open("xb") as out:
        out.write(data)
    if digest(path, stop) != hashlib.sha256(data).digest():
        raise Problem("Output checksum mismatch. Inspect the new file.")


def safe_archive(path):
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        if len(items)>1500 or sum(i.file_size for i in items)>48*1024*1024:
            raise Problem("Office document is too large to inspect safely.")
        if any(i.filename.lower().endswith("vbaproject.bin") for i in items):
            raise Problem("Macro-enabled files are blocked.")


def extract(path, stop):
    check(stop)
    ext = path.suffix.lower()
    if ext not in READ or path.stat().st_size>15*1024*1024:
        raise Problem("Use a supported document of at most 15 MiB.")
    pieces = []
    clipped = False
    count = 0
    def put(line):
        nonlocal count, clipped
        pieces.append(line[:max(0, LIMIT-count)])
        count += len(line)+1
        clipped |= count >= LIMIT
        return clipped
    if ext in (".xlsx",".docx",".pptx"):
        safe_archive(path)
    if ext == ".docx":
        from docx import Document
        doc = Document(path)
        for p in doc.paragraphs:
            check(stop)
            if put(p.text):
                break
        for table in doc.tables[:20]:
            if clipped:
                break
            for row in table.rows:
                check(stop)
                if put(" | ".join(c.text for c in row.cells)):
                    break
    elif ext == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            clipped = len(book.sheetnames)>8
            for sheet in book.worksheets[:8]:
                put("["+sheet.title+"]")
                if (sheet.max_row or 0)>1000 or (sheet.max_column or 0)>40:
                    clipped = True
                for r in sheet.iter_rows(max_row=min(sheet.max_row or 1000,1000),
                                         max_col=min(sheet.max_column or 40,40),values_only=True):
                    check(stop)
                    if put(" | ".join("" if x is None else str(x) for x in r).rstrip(" |")):
                        break
                if count >= LIMIT:
                    break
        finally:
            book.close()
    elif ext==".pptx":
        from .office import ppt
        deck=ppt()(str(path))
        clipped=len(deck.slides)>60
        for i,slide in enumerate(deck.slides):
            check(stop)
            if i>=60 or count>=LIMIT: break
            for shape in slide.shapes:
                if shape.has_text_frame and put(shape.text): break
    elif ext == ".pdf":
        from pypdf import PdfReader
        doc = PdfReader(path)
        if doc.is_encrypted:
            raise Problem("Encrypted PDFs are not supported.")
        clipped = len(doc.pages)>40
        for page in doc.pages[:40]:
            check(stop)
            if put(page.extract_text() or ""):
                break
    else:
        with path.open(encoding="utf-8-sig") as src:
            put(src.read(LIMIT+1))
    data = "\n".join(pieces).strip()
    if not data:
        raise Problem("No readable text found. For scans, try OCR on an image.")
    return data, clipped


def summary(data, n=5):
    # Local, deterministic extractive fallback. Preserve the order of selected sentences.
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+", data) if s.strip()][:1600]
    if not sentences:
        raise Problem("There is no text to summarize.")
    words = [set(re.findall(r"\w{3,}", s.casefold())) - set("the this that and with from for are was have been into they their".split()) for s in sentences]
    counts = Counter(w for line in words for w in line)
    def score(i):
        return sum(counts[w] for w in words[i]) / max(1,len(words[i])**0.6)
    selected = sorted(sorted(range(len(words)), key=score, reverse=True)[:n])
    return "\n".join("• "+sentences[i][:500]+("…" if len(sentences[i])>500 else "") for i in selected)


def safe_cells(body):
    rows = []
    for row in csv.reader(io.StringIO(body)):
        if len(rows)>=1000 or len(row)>50 or any(len(s)>10000 for s in row):
            raise Problem("Keep tables below 1,000 rows, 50 columns and 10,000 characters per cell.")
        rows.append([("'"+s if s.lstrip().startswith(("=", "+", "-", "@")) else s) for s in row])
    return rows or [[""]]


def render(ext, body, title=None):
    if ext not in WRITE:
        raise Problem("Choose TXT, MD, DOCX, XLSX or CSV.")
    if ext in {".txt",".md"}:
        return body.encode("utf-8")
    stream = io.BytesIO()
    if ext == ".docx":
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        d = Document()
        d.styles["Normal"].font.name = "Calibri"
        d.styles["Normal"].font.size = Pt(11)
        if title:
            sec = d.sections[0]
            sec.top_margin = sec.bottom_margin = Inches(.9)
            sec.header.paragraphs[0].add_run("J A R V I S     /     R E S E A R C H    N O T E S").font.color.rgb = RGBColor.from_string("057F89")
            d.add_heading(title,0)
            d.add_paragraph("Working draft   •   "+date.today().strftime("%d %B %Y"),style="Subtitle")
            sec.footer.paragraphs[0].text = "AI-assisted draft   /   Check facts and sources before sharing"
        for line in body.splitlines():
            if title and line.startswith("#"):
                d.add_heading(line.lstrip("# "),level=1)
            elif title and line.startswith(("- ","* ")):
                d.add_paragraph(line[2:],style="List Bullet")
            else:
                d.add_paragraph(line)
        d.save(stream)
    else:
        rows = safe_cells(body)
        if ext==".csv":
            out = io.StringIO(newline="")
            csv.writer(out).writerows(rows)
            return out.getvalue().encode("utf-8-sig")
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
        book = Workbook()
        sheet = book.active
        sheet.title = "Data"
        for row in rows:
            sheet.append(row)
        for c in sheet[1]:
            c.fill = PatternFill("solid",fgColor="104562")
            c.font = Font(bold=True,color="FFFFFF")
        if len(rows)>1:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
        for i in range(sheet.max_column):
            sheet.column_dimensions[get_column_letter(i+1)].width = min(50, max(14, max((len(r[i]) if len(r)>i else 0) for r in rows)+3))
        book.save(stream)
    return stream.getvalue()


def _extract_worker(pipe,args):
    import threading, logging
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    try:
        pipe.send((True,extract(Path(args[0]),threading.Event())))
    except Problem as exc:
        pipe.send((False,str(exc)))
    except Exception as exc:
        pipe.send((False,"Cannot extract this document ("+type(exc).__name__+"). Check format, encoding and integrity."))
    finally:
        pipe.close()


def read_document(path,stop):
    from .windows import isolated
    return isolated(_extract_worker,(str(path),),stop,22)


def sheet_csv(path,stop):
    from openpyxl import load_workbook
    safe_archive(path)
    book=load_workbook(path,read_only=True,data_only=False,keep_links=False)
    try:
        if len(book.sheetnames)!=1:
            raise Problem("CSV conversion requires a single worksheet.")
        out=io.StringIO(newline="")
        writer=csv.writer(out)
        for i,row in enumerate(book.active.iter_rows(values_only=True)):
            check(stop)
            if i>=1000 or len(row)>50:
                raise Problem("Worksheet is too large.")
            writer.writerow(row)
        return out.getvalue()
    finally:
        book.close()
