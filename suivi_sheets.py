"""Google Sheets. Lecture limitée au suivi à distance et écriture d’une cellule N."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from urllib.parse import quote
import suivi

CONFIG = Path.home()/".epg_course"
CLIENT = CONFIG/"credentials.json"
TARGET = CONFIG/"sheets.json"
NAME = "À distance plateforme"
SCOPE = "https://www.googleapis.com/auth/spreadsheets"


def read_target(path):
    """An optional local file pins the destination before any network access."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        book, gid = data["spreadsheet_id"], data["gid"]
        if (isinstance(book, str) and re.fullmatch(r"[A-Za-z0-9_-]{10,200}", book)
                and book != "REMPLACER_PAR_ID" and type(gid) is int and 0 <= gid < 2**31):
            return book, gid
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return "", None


BOOK, GID = read_target(TARGET)
URL = f"https://docs.google.com/spreadsheets/d/{BOOK}/edit#gid={GID}" if BOOK else ""
BASE = f"https://sheets.googleapis.com/v4/spreadsheets/{BOOK}" if BOOK else ""


def require_target():
    if not BASE:
        raise ValueError("Configurez le classeur dans ~/.epg_course/sheets.json puis relancez l’application.")


RANGES = "'"+NAME+"'!"
CELL_FIELDS = "userEnteredValue,textFormatRuns,dataValidation,chipRuns,userEnteredFormat(textFormat(link)),formattedValue"
MODULE_RX = re.compile(r"(?im)^[ \t]*m(?:odule)?[ \t.°_-]*0*(\d{1,3})(?!\d)(?=[ \t:–—.\-\r\n]|$)[ \t:–—.\-]*")


def block(number,title):
    return "M"+str(number)+"\n"+suivi.compact(title)


def cell_text(cell):
    return cell.get("userEnteredValue",{}).get("stringValue","")


def inspect_cell(cell, number, title):
    """Preserve history byte for byte; append only. Do not guess which title to replace."""
    raw=cell_text(cell)
    if (cell.get("userEnteredValue") and "stringValue" not in cell["userEnteredValue"]) or cell.get("dataValidation") or cell.get("chipRuns"):
        raise ValueError("Formule, puce ou validation en colonne N. Vérifiez cette cellule manuellement.")
    if cell.get("userEnteredFormat",{}).get("textFormat",{}).get("link"):
        raise ValueError("Lien appliqué à toute la cellule. Complétez le suivi manuellement pour le conserver.")
    if (cell.get("formattedValue") or "") and not raw:
        raise ValueError("La cellule N est calculée. Écriture automatique refusée.")
    titles = list(MODULE_RX.finditer(raw))
    matches=[(i,m) for i,m in enumerate(titles) if int(m[1])==number]
    if len(matches)>1:
        return "conflict",raw
    extra = block(number,title)
    if matches:
        i,m=matches[0]
        rest=raw[m.end():titles[i+1].start() if i+1<len(titles) else len(raw)]
        if rest.strip():
            lines=[s.strip() for s in rest.splitlines() if s.strip()]
            if lines and suivi.compact(lines[0]).casefold()==suivi.compact(title).casefold():
                return "exists",raw
            return "conflict",raw
        if i!=len(titles)-1:
            return "conflict",raw
        extra=suivi.compact(title)
    elif re.search(r"(?i)(?<!\w)m(?:odule)?\s*0*"+str(number)+r"(?!\d)\b",raw):
        return "conflict",raw
    suffix=("" if not raw or raw.endswith(("\n","\r")) else "\n")+extra
    if len((raw+suffix).encode("utf-16-le"))//2>50000:
        raise ValueError("Historique trop long pour une seule cellule.")
    return "append",raw+suffix


def runs_after(cell):
    runs=copy.deepcopy(cell.get("textFormatRuns",[]))
    end=len(cell_text(cell).encode("utf-16-le"))//2
    if not runs:
        return []
    if any(r.get("startIndex",0)>end for r in runs):
        raise ValueError("Mise en forme de la cellule non reconnue.")
    runs=[r for r in runs if r.get("startIndex",0)<end]
    # End any inherited link, font or emphasis at the original text boundary.
    if runs and runs[-1].get("format"):
        runs.append({"startIndex":end,"format":{}})
    return runs


def request_for(row, cell, updated):
    if type(row) is not int or row<2 or updated==cell_text(cell) or not updated.startswith(cell_text(cell)):
        raise ValueError("Seul l’ajout au texte existant est autorisé.")
    value={"userEnteredValue":{"stringValue":updated}}
    runs=runs_after(cell)
    if runs:
        value["textFormatRuns"]=runs
    return {"requests":[{"updateCells":{"start":{"sheetId":GID,"rowIndex":row-1,"columnIndex":13},
              "rows":[{"values":[value]}],"fields":"userEnteredValue,textFormatRuns"}}]}


def local_client():
    return next((f for f in (CLIENT,Path(__file__).with_name("credentials.json")) if f.is_file()),None)


def connect(reauth=False):
    """Desktop OAuth. Only the refresh token goes to the current user's Windows keyring."""
    require_target()
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    import keyring
    path=local_client()
    if not path:
        raise ValueError("Ajoutez le fichier OAuth credentials.json dans ~/.epg_course puis reconnectez Google Sheets.")
    params=json.loads(path.read_text(encoding="utf-8-sig")).get("installed",{})
    if (params.get("auth_uri") not in ("https://accounts.google.com/o/oauth2/auth","https://accounts.google.com/o/oauth2/v2/auth")
            or params.get("token_uri")!="https://oauth2.googleapis.com/token" or not params.get("client_id","").endswith(".apps.googleusercontent.com")):
        raise ValueError("Utilisez le fichier JSON d’un client OAuth Google de type Application de bureau.")
    service="EPG Course Automation · Sheets"
    client=params["client_id"]
    secret=None if reauth else keyring.get_password(service,client)
    if secret:
        creds=Credentials(None,refresh_token=secret,token_uri=params["token_uri"],client_id=client,
                          client_secret=params["client_secret"],scopes=[SCOPE])
        try:
            creds.refresh(Request())
        except Exception:
            raise RuntimeError("Session Google expirée. Cliquez sur « Reconnecter Google Sheets ».") from None
    else:
        flow=InstalledAppFlow.from_client_config({"installed":params},scopes=[SCOPE],autogenerate_code_verifier=True)
        creds=flow.run_local_server(host="127.0.0.1",port=0,timeout_seconds=240,
            authorization_prompt_message="",success_message="Compte Google connecté. Revenez à EPG Course Automation.",
            prompt="select_account consent",access_type="offline")
        if creds.refresh_token:
            keyring.set_password(service,client,creds.refresh_token)
    return Tracker(creds.token)


class Tracker:
    def __init__(self, token):
        self.token=token

    def request(self, suffix="", params=None, body=None):
        require_target()
        import requests
        try:
            result=requests.request("POST" if body is not None else "GET",BASE+suffix,
                params=params, json=body, headers={"Authorization":"Bearer "+self.token},
                timeout=(12,40),allow_redirects=False)
        except requests.RequestException:
            raise RuntimeError("Connexion Google Sheets interrompue. Contrôlez l’historique avant toute nouvelle action.") from None
        if result.status_code!=200:
            raise RuntimeError(f"Google Sheets ({result.status_code}). Vérifiez le compte, les droits sur le classeur et l’activation de l’API Sheets.")
        return result.json()

    def values(self,rng):
        path="/values/"+quote(RANGES+rng,safe="")
        return self.request(path).get("values",[])

    def people(self, student_name):
        meta=self.request(params={"fields":"spreadsheetId,sheets(properties(sheetId,title,gridProperties(rowCount)))"})
        tabs=[s["properties"] for s in meta["sheets"] if s["properties"]["sheetId"]==GID]
        if meta.get("spreadsheetId")!=BOOK or len(tabs)!=1 or tabs[0]["title"]!=NAME:
            raise ValueError("Le classeur ou l’onglet de suivi a changé.")
        headers=self.values("C1:N1")[0]
        if len(headers)<12 or suivi.words(headers[0])!=["nom","et","prenom"] or suivi.words(headers[11])[:2]!=["modules","etudies"]:
            raise ValueError("Les en-têtes C et N ont changé. Contrôlez l’onglet À distance plateforme.")
        found=[]
        for start in range(2,tabs[0]["gridProperties"]["rowCount"]+1,1000):
            end=min(start+999,tabs[0]["gridProperties"]["rowCount"])
            for n,row in enumerate(self.values(f"C{start}:C{end}"),start):
                if row and suivi.same_person(row[0],student_name):
                    found.append(n)
        if not found:
            raise ValueError("Étudiant introuvable dans la colonne C de l’onglet À distance plateforme.")
        return found

    def detail(self,row,student_name):
        ranges=[RANGES+f"C{row}",RANGES+f"K{row}:L{row}",RANGES+f"N{row}"]
        data=self.request(params={"ranges":ranges,"fields":"sheets(properties(sheetId),data(startRow,startColumn,rowData(values("+CELL_FIELDS+"))))"})
        sheets=data.get("sheets",[])
        if len(sheets)!=1 or sheets[0]["properties"]["sheetId"]!=GID:
            raise ValueError("Onglet inattendu.")
        bycol={}
        for grid in sheets[0].get("data",[]):
            if grid.get("startRow",0)!=row-1:
                raise ValueError("Le numéro de ligne a changé.")
            cells=(grid.get("rowData") or [{}])[0].get("values",[])
            bycol[grid["startColumn"]]=cells
        if set(bycol)!={2,10,13}:
            raise RuntimeError("Lecture incomplète des colonnes de suivi.")
        name=(bycol[2] or [{}])[0].get("formattedValue","")
        if not suivi.same_person(name,student_name):
            raise RuntimeError("La ligne ne correspond plus à l’étudiant sélectionné.")
        return {"row":row,"name":name,"program":" · ".join(c.get("formattedValue","") for c in bycol[10]),
                "cell":(bycol[13] or [{}])[0]}

    def preview(self,state):
        assigned=suivi.need(state,"assigned")["assigned"]
        name=assigned["student"]["name"]
        rows=self.people(name)
        return [self.detail(i,name) for i in rows]

    def apply(self,folder,state,detail,*,confirmed=False):
        if confirmed is not True:
            raise ValueError("Confirmation Google Sheets requise.")
        assigned=suivi.need(state,"assigned")["assigned"]
        name=assigned["student"]["name"]
        row=detail["row"]
        if row not in self.people(name) or self.detail(row,name)!=detail:
            raise ValueError("La ligne a changé depuis l’aperçu. Relisez Google Sheets avant de confirmer.")
        cell=detail["cell"]
        action,updated=inspect_cell(cell,assigned["number"],state["plan"]["title"])
        if action=="conflict":
            raise ValueError("Ce numéro de module est déjà utilisé. Aucun texte n’a été remplacé.")
        receipt={"cell":f"N{row}","action":action,"before":suivi.digest(cell),"after":suivi.digest(updated)}
        if action=="exists":
            suivi.begin(folder,state,"sheet",receipt,confirmed=confirmed)
            suivi.finish(folder,state,"sheet",dict(receipt,verification="déjà présent"))
            return
        body=request_for(row,cell,updated)
        suivi.begin(folder,state,"sheet",receipt,confirmed=confirmed)
        self.request(":batchUpdate",body=body)
        saved=self.detail(row,name)["cell"]
        def links(c):
            return [(r.get("startIndex",0),r["format"]["link"].get("uri")) for r in c.get("textFormatRuns",[]) if r.get("format",{}).get("link")]
        if cell_text(saved)!=updated or links(saved)!=links(cell):
            raise RuntimeError("La cellule ou ses liens n’ont pas pu être vérifiés. Contrôlez la ligne dans Sheets.")
        suivi.finish(folder,state,"sheet",dict(receipt,verification="Google Sheets"))


def manual(folder,state,*,checked=False):
    suivi.need(state,"assigned")
    suivi.begin(folder,state,"sheet",{"action":"manuel"},confirmed=checked)
    suivi.finish(folder,state,"sheet",{"action":"manuel","verification":"administrateur"})
