"""Prévisualisation locale et envoi individuel uniquement sur confirmation explicite."""
import re
import time
from collections import Counter
from urllib.parse import urlsplit

import suivi

HOME="https://web.whatsapp.com/"
SEARCH='#side [role="textbox"][contenteditable="true"], #side input[type="text"], #side input[type="search"], #side [contenteditable="true"][data-tab]'
TITLES='#pane-side [role="row"] span[title][dir="auto"], #pane-side [role="listitem"] span[title][dir="auto"], #pane-side span[title][dir="auto"]'
CHAT='#main header'
COMPOSER='#main footer [contenteditable="true"][role="textbox"]'
OUT='#main .message-out'


def clean_text(text):
    text=re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "",text)
    return suivi.compact(text.replace("*",""))


def matches(name, label):
    tokens=suivi.words(name)
    actual=suivi.words(label)
    return len(tokens)>=2 and Counter(tokens)==Counter(actual[:len(tokens)])


def site(page):
    if (urlsplit(page.url).scheme,urlsplit(page.url).netloc)!=("https","web.whatsapp.com"):
        raise RuntimeError("L’adresse de WhatsApp Web a changé.")


def one(locator, label):
    if locator.count()!=1 or not locator.first.is_visible():
        raise RuntimeError(label+" non identifié de façon unique. Vérifiez la conversation.")
    return locator.first


def login(page):
    page.goto(HOME,wait_until="domcontentloaded",timeout=90000)
    site(page)
    try:
        page.locator(SEARCH).first.wait_for(state="visible",timeout=180000)
    except Exception:
        raise RuntimeError("Connexion WhatsApp Web requise. Scannez le QR code dans Chrome puis relancez la recherche.") from None


def search_once(page,query,name):
    site(page)
    search=one(page.locator(SEARCH),"Champ de recherche WhatsApp")
    search.fill(query)
    # Let the search results settle. Never click the first result blindly.
    previous=None
    same=0
    for _ in range(14):
        page.wait_for_timeout(350)
        candidates=[]
        for elem in page.locator(TITLES).all():
            title=elem.get_attribute("title") or ""
            if elem.is_visible() and matches(name,title):
                candidates.append((title,elem))
        labels=[t for t,_ in candidates]
        same=same+1 if labels==previous else 0
        previous=labels
        if labels and same>=2:
            return candidates
    return []


def find(page,name):
    if len(suivi.words(name))<2:
        raise ValueError("Indiquez le nom complet du contact.")
    login(page)
    tokens=name.split()
    for query in dict.fromkeys([name, " ".join(reversed(tokens)), max(tokens,key=len)]):
        candidates=search_once(page,query,name)
        if candidates:
            labels=[t for t,_ in candidates]
            return [{"label":label,"query":query} for label in dict.fromkeys(labels) if labels.count(label)==1]
    return []


def chat_check(page,contact):
    site(page)
    header=one(page.locator(CHAT),"Conversation WhatsApp")
    titles=[x.get_attribute("title") for x in header.locator("span[title]").all() if x.is_visible()]
    if titles.count(contact["label"])!=1:
        raise RuntimeError("Le nom de la conversation ne correspond pas au contact approuvé.")
    # Group and community chats must not receive a student's individual notice.
    if (header.locator('[data-icon*="group"], [data-testid*="group-info"], [data-icon*="community"]').count()
            or re.search(r"\b(?:participants?|members?|membres?|group info|infos du groupe)\b",header.inner_text(),re.I)):
        raise RuntimeError("Conversation de groupe détectée. Envoi bloqué.")
    return one(page.locator(COMPOSER),"Zone de rédaction")


def outgoing(page, message):
    expected=clean_text(message)
    found=[]
    for row in page.locator(OUT).all():
        texts=row.locator('span.selectable-text, [data-testid="msg-text"]').all_inner_texts()
        if any(clean_text(t)==expected for t in texts):
            found.append(row)
    return found


def send(page, folder, state, contact, message, *, confirmed=False):
    log=suivi.need(state,"assigned")
    if confirmed is not True or log.get("pending") or log.get("whatsapp"):
        raise ValueError("Envoi non autorisé, déjà traité ou à vérifier.")
    name=log["assigned"]["student"]["name"]
    if not matches(name,contact["label"]) or not message.strip() or len(message)>3500:
        raise ValueError("Contrôlez le contact et le contenu du message.")
    login(page)
    choices=[item for label,item in search_once(page,contact["query"],name) if label==contact["label"]]
    if len(choices)!=1:
        raise RuntimeError("Contact absent ou ambigu. Aucun message envoyé.")
    choices[0].click()
    page.locator(COMPOSER).first.wait_for(state="visible",timeout=20000)
    page.wait_for_timeout(950)
    compose=chat_check(page,contact)
    if outgoing(page,message):
        raise ValueError("Un message identique est déjà visible dans cette discussion. Aucun nouvel envoi.")
    if clean_text(compose.inner_text()):
        raise ValueError("La conversation contient déjà un brouillon. Vérifiez-le dans WhatsApp avant de continuer.")
    compose.click()
    # insert_text inserts line breaks without ever pressing Enter.
    page.keyboard.insert_text(message)
    page.wait_for_timeout(400)
    compose=chat_check(page,contact)
    if clean_text(compose.inner_text())!=clean_text(message):
        raise RuntimeError("Le texte saisi n’a pas pu être contrôlé. Vérifiez le brouillon WhatsApp.")
    button=one(page.locator('#main footer button:has([data-icon="send"]), #main footer [role="button"]:has([data-icon="send"]), #main footer button[aria-label="Envoyer"], #main footer button[aria-label="Send"]'),"Bouton d’envoi")
    receipt={"contact":contact["label"],"message_hash":suivi.digest(message)}
    suivi.begin(folder,state,"whatsapp",receipt,confirmed=confirmed)
    button.click(timeout=12000)
    until=time.monotonic()+22
    while time.monotonic()<until:
        page.wait_for_timeout(450)
        chat_check(page,contact)
        rows=outgoing(page,message)
        if len(rows)==1 and rows[0].locator('[data-icon="msg-check"], [data-icon="msg-dblcheck"], [data-icon="msg-dblcheck-ack"]').count():
            suivi.finish(folder,state,"whatsapp",dict(receipt,verification="WhatsApp Web · coche d’envoi"))
            return
    raise RuntimeError("Envoi incertain. Contrôlez la conversation avant toute nouvelle tentative.")


def manual(folder,state,message,*,checked=False):
    data={"message_hash":suivi.digest(message),"verification":"envoi manuel confirmé"}
    suivi.begin(folder,state,"whatsapp",data,confirmed=checked)
    suivi.finish(folder,state,"whatsapp",data)
