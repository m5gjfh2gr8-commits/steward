"""
Endpunkte für die Einkaufsliste (JSON, für die iPhone-App)

Nicht /einkauf - das ist schon die Seite der Weboberfläche (router/web.py),
genau wie bei /tasks (JSON) und /todos (Seite)
"""

from fastapi import APIRouter, Depends, HTTPException

from app.dienste import einkauf
from app.modelle import EinkaufAenderung, EinkaufAnfrage
from app.sicherheit import api_key_pruefen

router = APIRouter(prefix="/einkaufsliste", tags=["einkauf"], dependencies=[Depends(api_key_pruefen)])


@router.get("")
def liste():
    return einkauf.liste_holen()


@router.post("")
def anlegen(anfrage: EinkaufAnfrage):
    ergebnis = einkauf.anlegen(anfrage.artikel)
    if ergebnis is None:
        raise HTTPException(status_code=422, detail="Artikel ist leer")
    return ergebnis


# steht vor /{eintrag_id}, damit "gekaufte" nicht als Nummer gelesen wird
@router.delete("/gekaufte")
def gekaufte_loeschen():
    return {"gelöscht": einkauf.gekaufte_loeschen()}


@router.patch("/{eintrag_id}")
def aendern(eintrag_id: int, anfrage: EinkaufAenderung):
    ergebnis = einkauf.aendern(eintrag_id, anfrage.artikel, anfrage.gekauft)
    if ergebnis is None:
        raise HTTPException(status_code=404, detail="Artikel gibt es nicht")
    return ergebnis


@router.delete("/{eintrag_id}")
def loeschen(eintrag_id: int):
    if not einkauf.loeschen(eintrag_id):
        raise HTTPException(status_code=404, detail="Artikel gibt es nicht")
    return {"gelöscht": True}
