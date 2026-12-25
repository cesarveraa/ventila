import sys
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ventila.api import crear_app
from ventila.base import Base, ahora
from ventila.simular import CASA, simular

sys.path.insert(0, str(Path(__file__).parent.parent / "esp32"))
from control import Control  # noqa: E402

CLAVE = {"X-Clave": "admin-de-prueba"}


@pytest.fixture
def base(tmp_path):
    return Base(str(tmp_path / "prueba.db"))


@pytest.fixture
def cliente(base):
    return TestClient(crear_app(base, "admin-de-prueba"))


@pytest.fixture
def nodo(cliente):
    h = cliente.post("/api/habitaciones", json={"nombre": "Sala", "temp_umbral": 24}, headers=CLAVE).json()["id"]
    return h, cliente.post(f"/api/habitaciones/{h}/nodos", json={"nombre": "ESP32"}, headers=CLAVE).json()


def lectura(**cambios):
    return {"temperatura": 22.5, "humedad": 40, "co": 400, "ventilador": False, **cambios}


def test_el_nodo_envia_y_recibe_los_umbrales(cliente, nodo):
    habitacion, n = nodo
    quien = {"X-Nodo": n["clave"]}
    r = cliente.post("/api/lecturas", json=lectura(ventilador=True), headers=quien)
    assert r.status_code == 201 and r.json() == {"temp_umbral": 24, "co_umbral": 2000}
    ultima = cliente.get("/api/habitaciones").json()[0]["nodos"][0]["ultima"]
    assert (ultima["temperatura"], ultima["ventilador"]) == (22.5, True)

    assert cliente.put(f"/api/habitaciones/{habitacion}", json={"temp_umbral": 21, "co_umbral": 900}, headers=CLAVE).status_code == 204
    assert cliente.post("/api/lecturas", json=lectura(), headers=quien).json() == {"temp_umbral": 21, "co_umbral": 900}


def test_sin_clave_no_se_escribe(cliente, nodo):
    assert cliente.post("/api/lecturas", json=lectura(), headers={"X-Nodo": "otra"}).status_code == 401
    assert cliente.post("/api/lecturas", json=lectura()).status_code == 401
    for metodo, ruta in [("post", "/api/habitaciones"), ("put", "/api/habitaciones/1"), ("post", "/api/habitaciones/1/nodos")]:
        assert getattr(cliente, metodo)(ruta, json={"nombre": "x"}).status_code == 403
    assert cliente.delete("/api/habitaciones/1", headers={"X-Clave": "mala"}).status_code == 403


def test_la_clave_del_nodo_no_queda_a_la_vista(cliente, nodo, base):
    clave = nodo[1]["clave"]
    assert clave not in cliente.get("/api/habitaciones").text
    assert clave not in str(base._filas("select * from nodo"))


def test_acepta_un_sensor_que_falla_y_rechaza_valores_imposibles(cliente, nodo):
    quien = {"X-Nodo": nodo[1]["clave"]}
    assert cliente.post("/api/lecturas", json=lectura(temperatura=None, humedad=None), headers=quien).status_code == 201
    assert cliente.get("/api/habitaciones").json()[0]["nodos"][0]["ultima"]["temperatura"] is None
    for malo in ({"temperatura": 200}, {"humedad": 120}, {"co": 9000}, {"co": -1}):
        assert cliente.post("/api/lecturas", json=lectura(**malo), headers=quien).status_code == 422


def test_habitacion_repetida_o_inexistente(cliente, nodo):
    assert cliente.post("/api/habitaciones", json={"nombre": "Sala"}, headers=CLAVE).status_code == 409
    assert cliente.post("/api/habitaciones/99/nodos", json={"nombre": "x"}, headers=CLAVE).status_code == 404
    assert cliente.get("/api/nodos/99/historia").status_code == 404


def test_borrar_una_habitacion_borra_lo_suyo(cliente, nodo, base):
    habitacion, n = nodo
    cliente.post("/api/lecturas", json=lectura(), headers={"X-Nodo": n["clave"]})
    assert cliente.delete(f"/api/habitaciones/{habitacion}", headers=CLAVE).status_code == 204
    assert base._filas("select * from lectura") == []
    assert cliente.post("/api/lecturas", json=lectura(), headers={"X-Nodo": n["clave"]}).status_code == 401


def test_la_historia_promedia_y_respeta_el_periodo(base):
    n, _ = base.crear_nodo(base.crear_habitacion("Sala", 25, 2000), "ESP32")
    for minutos in range(0, 240):
        base.guardar_lectura(n, 20 + minutos % 2, 40, 500, minutos % 2 == 0, ahora() - timedelta(minutes=minutos))
    una = base.historia(n, 1, puntos=6)
    assert 6 <= len(una) <= 7
    assert all(20 <= p["temperatura"] <= 21 and 0 <= p["ventilador"] <= 1 for p in una)
    assert [p["momento"] for p in una] == sorted(p["momento"] for p in una)
    assert len(base.historia(n, 4)) <= 121


def test_limpia_lo_viejo(base):
    n, _ = base.crear_nodo(base.crear_habitacion("Sala", 25, 2000), "ESP32")
    base.guardar_lectura(n, 20, 40, 500, False, ahora() - timedelta(days=40))
    base.guardar_lectura(n, 20, 40, 500, False)
    assert base.limpiar(30) == 1


def test_pide_una_clave_para_arrancar(base, monkeypatch):
    monkeypatch.delenv("VENTILA_CLAVE", raising=False)
    with pytest.raises(RuntimeError):
        crear_app(base)


def test_el_ventilador_no_prende_y_apaga_a_cada_rato():
    c = Control(25, 2000)
    assert [c.decidir(t, 400) for t in (24.9, 25.1, 24.9, 24.6, 24.5, 24.9)] == [False, True, True, True, False, False]


def test_el_gas_manda_aunque_falle_la_temperatura():
    c = Control(25, 2000)
    assert [c.decidir(None, co) for co in (400, 2100, 1950, 1900)] == [False, True, True, False]


def test_la_casa_inventada_usa_el_ventilador(base):
    simular(base)
    casa = base.habitaciones()
    assert [h["nombre"] for h in casa] == [c[0] for c in CASA]
    cocina = base.historia(casa[3]["nodos"][0]["id"], 24)
    assert max(p["co_maximo"] for p in cocina) > 1500
    assert any(p["ventilador"] for p in cocina) and any(not p["ventilador"] for p in cocina)
