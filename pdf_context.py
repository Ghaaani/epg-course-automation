"""Extract bounded, chapter-specific pedagogical text locally (no OCR or API)."""
import re
from pathlib import Path
import core

MAX_TOTAL=90000
MAX_CHAPTER=5000
MAX_PAGES=8


def extract(folder,state):
    """Only confirmed matched PDFs; verify the recorded files before reading.

    Returns bounded excerpts as data, not instructions. No raw PDF, absolute
    path, or credentials are sent to Codex by this module.
    """
    paths=core.pdf_sources(folder,state)
    if not paths: return []
    try:
        import pymupdf
    except ImportError:
        raise ValueError("PyMuPDF absent : relancez START_EPG.bat pour installer les dépendances.") from None
    limit=min(MAX_CHAPTER,MAX_TOTAL//len(paths))
    if limit<250:
        raise ValueError("Trop de chapitres PDF pour une analyse unique ; utilisez un plan manuel ou divisez le cours.")
    evidence=[]
    for n,path in paths.items():
        try:
            with pymupdf.open(path) as doc:
                if doc.needs_pass: raise ValueError("PDF protégé")
                # Read the first pages in order, keeping the heading and early content.
                parts=[]; remaining=limit
                for index in range(min(MAX_PAGES,len(doc))):
                    txt=doc[index].get_text("text",sort=True)
                    txt=re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]","",txt).strip()
                    if txt:
                        piece=txt[:remaining]; parts.append(piece); remaining-=len(piece)+1
                    if remaining<=0: break
                text="\n".join(parts)
                if len(re.findall(r"\w",text))<30:
                    raise ValueError("texte insuffisant (PDF scanné ou image)")
        except Exception as exc:
            # Do not transmit exception strings that might contain paths or content.
            raise ValueError(f"Analyse PDF impossible : {path.name}. Vérifiez que le PDF contient du texte sélectionnable et n’est pas protégé. Utilisez le plan manuel si nécessaire (OCR non intégré).") from None
        evidence.append({"n":n,"pdf":path.name,"excerpt":text})
    return evidence
