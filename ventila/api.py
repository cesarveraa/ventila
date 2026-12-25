import os
import secrets
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .base import Base, Repetida

WEB = Path(__file__).parent.parent / "web"
DIAS_GUARDADOS = 30
CO_MAXIMO = 4095  # el conversor del ESP32 es de 12 bits


class Umbrales(BaseModel):
    temp_umbral: float = Field(25, ge=0, le=60)
    co_umbral: int = Field(2000, ge=1, le=CO_MAXIMO)


class HabitacionNueva(Umbrales):
    nombre: str = Field(min_length=1, max_length=40)


class NodoNuevo(BaseModel):
    nombre: str = Field(min_length=1, max_length=40)


class Lectura(BaseModel):
    # Sin valor cuando el sensor falla: un cero parecería una temperatura real.
    temperatura: float | None = Field(None, ge=-40, le=80)
    humedad: float | None = Field(None, ge=0, le=100)
    co: int = Field(ge=0, le=CO_MAXIMO)
    ventilador: bool


def crear_app(base: Base | None = None, clave_admin: str | None = None) -> FastAPI:
    base = base or Base(os.getenv("VENTILA_BASE", "ventila.db"))
    clave_admin = clave_admin or os.getenv("VENTILA_CLAVE", "")
    if not clave_admin:
        raise RuntimeError("Define VENTILA_CLAVE: es la contraseña para crear y cambiar habitaciones.")
    base.limpiar(DIAS_GUARDADOS)
    app = FastAPI(title="Ventila")

    def solo_admin(clave: Annotated[str, Header(alias="X-Clave")] = "") -> None:
        if not secrets.compare_digest(clave.encode(), clave_admin.encode()):
            raise HTTPException(403, "La clave no es correcta.")

    def nodo_actual(clave: Annotated[str, Header(alias="X-Nodo")] = "") -> dict:
        nodo = base.nodo_por_clave(clave)
        if not nodo:
            raise HTTPException(401, "Este nodo no está registrado.")
        return nodo

    admin = [Depends(solo_admin)]

    @app.get("/api/habitaciones")
    def habitaciones() -> list[dict]:
        return base.habitaciones()

    @app.post("/api/habitaciones", status_code=201, dependencies=admin)
    def crear_habitacion(h: HabitacionNueva) -> dict:
        try:
            return {"id": base.crear_habitacion(h.nombre.strip(), h.temp_umbral, h.co_umbral)}
        except Repetida:
            raise HTTPException(409, "Ya hay una habitación con ese nombre.") from None

    @app.put("/api/habitaciones/{habitacion}", status_code=204, dependencies=admin)
    def cambiar(habitacion: int, u: Umbrales) -> None:
        if not base.cambiar_umbrales(habitacion, u.temp_umbral, u.co_umbral):
            raise HTTPException(404, "Esa habitación no existe.")

    @app.delete("/api/habitaciones/{habitacion}", status_code=204, dependencies=admin)
    def borrar(habitacion: int) -> None:
        if not base.borrar_habitacion(habitacion):
            raise HTTPException(404, "Esa habitación no existe.")

    @app.post("/api/habitaciones/{habitacion}/nodos", status_code=201, dependencies=admin)
    def crear_nodo(habitacion: int, n: NodoNuevo) -> dict:
        if not any(h["id"] == habitacion for h in base.habitaciones()):
            raise HTTPException(404, "Esa habitación no existe.")
        nodo, clave = base.crear_nodo(habitacion, n.nombre.strip())
        return {"id": nodo, "clave": clave}

    @app.post("/api/lecturas", status_code=201)
    def recibir(lectura: Lectura, nodo: Annotated[dict, Depends(nodo_actual)]) -> dict:
        """Guarda la lectura y responde los umbrales, para que el nodo use siempre los últimos."""
        base.guardar_lectura(nodo["id"], **lectura.model_dump())
        return {"temp_umbral": nodo["temp_umbral"], "co_umbral": nodo["co_umbral"]}

    @app.get("/api/nodos/{nodo}/historia")
    def historia(nodo: int, horas: Annotated[int, Query(ge=1, le=24 * DIAS_GUARDADOS)] = 24) -> list[dict]:
        if not base.existe_nodo(nodo):
            raise HTTPException(404, "Ese nodo no existe.")
        return base.historia(nodo, horas)

    app.mount("/", StaticFiles(directory=WEB, html=True))
    return app
