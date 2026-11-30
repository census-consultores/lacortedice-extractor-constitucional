"""Ritmo contra SATJE: techo del worker y topes del índice.

El 25-11 SATJE bloqueó las IPs que comparten tributaria, civil y
constitucional (~9 h sin consultar). El índice de causas antiguas de este
worker corría con 10 hilos y 0,3 s de pausa bajo un techo de 27 consultas/s."""
import json

import api


def test_el_techo_del_worker_es_parecido_a_tributaria():
    assert api._MAX_RPS <= 2.0


def test_el_indice_respeta_los_topes_aunque_el_job_traiga_otros(monkeypatch):
    # El job 3321 tiene guardado {"hilos": 10, "pausa": 0.3}: al reanudarlo
    # no puede volver con eso.
    from worker import indice_worker as iw
    visto = {}

    class _Pool:
        def __init__(self, max_workers):
            visto["hilos"] = max_workers
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def map(self, f, it):
            return []

    def falso_barrer(pf, a, pausa, max_vacias, detener, al_avanzar=None):
        visto["pausa"] = pausa
        return 0, 0

    monkeypatch.setattr(iw, "ThreadPoolExecutor", _Pool)
    monkeypatch.setattr(iw, "barrer_par", falso_barrer)
    monkeypatch.setattr(iw, "init_tablas", lambda: None)
    monkeypatch.setattr(iw.jm, "obtener_job", lambda i: {"parametros": json.dumps(
        {"prefijos": ["01281"], "años": ["2010"], "hilos": 10, "pausa": 0.3})})
    monkeypatch.setattr(iw.jm, "_actualizar", lambda *a, **k: None)
    import threading
    try:
        iw.ejecutar_job_indice(1, threading.Event(), threading.Event())
    except Exception:
        pass
    assert visto["hilos"] == iw.MAX_HILOS == 4
