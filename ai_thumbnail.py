"""Recovery of legacy pending thumbnails. V0.12 imports images manually."""
import hashlib, json
from pathlib import Path
import core, thumbnail
PENDING = "EPG_thumbnail_pending.jpg"

def plan_hash(state):
    return hashlib.sha256(json.dumps(state['plan'], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def candidate_bytes(folder,state):
    info = state.get('ai_thumbnail_pending')
    if not info or info.get('plan_hash') != plan_hash(state):
        raise ValueError('La proposition ne correspond plus au plan. Régénérez ou abandonnez-la.')
    path=Path(folder)/PENDING
    if not path.is_file() or path.stat().st_size>5_000_000:
        raise ValueError('Proposition introuvable ou invalide. Régénérez ou abandonnez-la.')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=info.get('sha256'):
        raise ValueError('Proposition modifiée. Régénérez ou abandonnez-la.')
    return raw


def approve(folder,state):
    raw=candidate_bytes(folder,state)
    path=Path(folder)/'EPG_thumbnail_AI.jpg'
    thumbnail.atomic_write(path,raw)
    state['thumbnail_file']=path.name
    state['ai_thumbnail_approved']=state.pop('ai_thumbnail_pending')
    state['thumbnail_origin']='codex' if state['ai_thumbnail_approved'].get('model')=='codex_builtin' else 'legacy'
    core.save(folder,state)
    # Keep the candidate file as a harmless local copy. It is no longer pending.
    return path


def discard(folder,state):
    state.pop('ai_thumbnail_pending',None)
    core.save(folder,state)
