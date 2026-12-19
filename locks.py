"""Cross-process advisory locks for V0.14 sessions on the same computer."""
import os, time
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def exclusive(path, *, wait=False, progress=lambda s:None):
    # Never unlink a lock file: another process might hold an open handle.
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("a+b") as f:
        f.seek(0,2)
        if f.tell()==0: f.write(b"0"); f.flush()
        def acquire():
            f.seek(0)
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        announced=False
        while True:
            try: acquire();break
            except OSError:
                if not wait: raise RuntimeError("Ce dossier est déjà en cours de traitement dans une autre fenêtre. Attendez la fin avant de reprendre.") from None
                if not announced:
                    progress("Import EPG en attente : une autre playlist utilise Chrome. Reprise automatique dès sa disponibilité.")
                    announced=True
                time.sleep(2)
        try:yield
        finally:
            f.seek(0)
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_UN)
