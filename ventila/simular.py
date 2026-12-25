"""Llena una base con una casa inventada: python -m ventila.simular"""

import math
import os
import random
import sys
from datetime import timedelta
from pathlib import Path

from .base import Base, ahora

sys.path.insert(0, str(Path(__file__).parent.parent / "esp32"))
from control import Control  # noqa: E402

# nombre, umbral de temperatura, umbral de gas, temperatura base, cuánto sube, hora más calurosa
CASA = [
    ("Dormitorio", 24, 1800, 18.5, 3.5, 15),
    ("Estudio", 23, 1800, 20, 5, 15),
    ("Sala", 25, 2000, 19.5, 4, 16),
    ("Cocina", 26, 1500, 20, 4, 13),
]


def simular(base: Base, horas: int = 24, cada_minutos: int = 2, semilla: int = 7) -> None:
    azar = random.Random(semilla)
    fin = ahora()
    for nombre, temp_umbral, co_umbral, piso, sube, pico in CASA:
        habitacion = base.crear_habitacion(nombre, temp_umbral, co_umbral)
        nodo, _ = base.crear_nodo(habitacion, f"ESP32 {nombre.lower()}")
        control = Control(temp_umbral, co_umbral)
        enfria = 0.0
        for minuto in range(horas * 60, -1, -cada_minutos):
            momento = fin - timedelta(minutes=minuto)
            hora = (momento.hour + momento.minute / 60 - 4) % 24  # hora de Bolivia
            calor = max(0, math.cos((hora - pico) / 24 * 2 * math.pi)) * sube
            co = 420 + azar.gauss(0, 25)
            if nombre == "Cocina":
                for comida in (7.5, 12.5, 19.5):
                    fuego = math.exp(-((hora - comida) ** 2) / 0.18)
                    calor += fuego * 4
                    co += fuego * 1500
            enfria += ((2.2 if control.encendido else 0) - enfria) * 0.15
            temperatura = round(piso + calor - enfria + azar.gauss(0, 0.12), 1)
            humedad = round(48 - calor * 2 + azar.gauss(0, 0.8), 1)
            encendido = control.decidir(temperatura, int(co))
            base.guardar_lectura(nodo, temperatura, humedad, max(0, int(co)), encendido, momento)


if __name__ == "__main__":
    ruta = os.getenv("VENTILA_BASE", "ventila.db")
    base = Base(ruta)
    if base.habitaciones():
        sys.exit(f"{ruta} ya tiene habitaciones. Usa otra base con VENTILA_BASE.")
    simular(base)
    print(f"Casa inventada guardada en {ruta}.")
