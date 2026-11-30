"""El índice marca que sigue vivo a mitad de un par, no solo al cerrarlo.

El 30-11-2026 un par grande llegó a 83 min sin latido y el vigilante mata a
los 90, aunque el índice seguía consultando SATJE."""
import json
import threading

from worker import indice_worker as iw


def _preparar(monkeypatch, respuestas):
    monkeypatch.setattr(iw, "_progreso", lambda p, a: {"terminado": False, "ultimo": 0})
    monkeypatch.setattr(iw, "_guardar", lambda *a: None)
    monkeypatch.setattr(iw, "ESPERA_CORTE_S", 0)
    monkeypatch.setattr(iw, "MIN_ANTES_DE_CORTAR", 1)

    def cab(numero):
        r = respuestas.pop(0) if respuestas else None
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(iw, "consultar_cabecera", cab)


def test_late_cada_vez_que_guarda_avance_dentro_del_par(monkeypatch):
    # 120 causas seguidas: guarda a las 50 y a las 100, y al terminar.
    _preparar(monkeypatch, [{"idMateria": 27}] * 120)
    latidos = []
    iw.barrer_par("01283", "2019", 0, 2, threading.Event(), lambda: latidos.append(1))
    assert len(latidos) == 3


def test_no_late_si_satje_no_responde_nada(monkeypatch):
    # Colgado de verdad: ninguna consulta responde, no hay avance, no hay latido.
    _preparar(monkeypatch, [OSError()] * (iw.REINTENTOS_CORTE + 1))
    latidos = []
    iw.barrer_par("01283", "2019", 0, 2, threading.Event(), lambda: latidos.append(1))
    assert latidos == []


def _correr_job(monkeypatch, latido_cada_s, veces):
    actualizaciones = []

    def falso_barrer(pf, a, pausa, max_vacias, detener, al_avanzar=None):
        for _ in range(veces):
            al_avanzar()
        return 10, 1

    monkeypatch.setattr(iw, "LATIDO_CADA_S", latido_cada_s)
    monkeypatch.setattr(iw, "barrer_par", falso_barrer)
    monkeypatch.setattr(iw, "init_tablas", lambda: None)
    monkeypatch.setattr(iw.jm, "obtener_job", lambda i: {"parametros": json.dumps(
        {"prefijos": ["01281"], "años": ["2010"]})})
    monkeypatch.setattr(iw.jm, "_actualizar", lambda job_id, **k: actualizaciones.append(k))
    iw.ejecutar_job_indice(1, threading.Event(), threading.Event())
    return [k for k in actualizaciones if set(k) == {"checkpoint"}]


def test_el_job_actualiza_el_latido_a_mitad_del_par(monkeypatch):
    assert len(_correr_job(monkeypatch, 0, 3)) == 3


def test_el_latido_se_limita_a_uno_por_minuto(monkeypatch):
    # Con 4 hilos guardando a la vez no se martilla la base.
    assert len(_correr_job(monkeypatch, 3600, 5)) == 1
