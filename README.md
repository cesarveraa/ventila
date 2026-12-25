# Ventila

Mide la temperatura y el gas de cada habitación con un ESP32, y enciende un ventilador cuando hace calor o el aire se carga. Una página muestra la casa como un plano, con lo que pasa en cada cuarto.

**[Probar la demo](https://cesarveraa.github.io/ventila/)**, con una casa inventada y sin sensores.

![Plano de una casa con la temperatura de cada habitación y los gráficos de la cocina](docs/ventila.png)

## Qué hace

- **Decide solo:** el ESP32 enciende el ventilador al pasar el umbral y lo apaga cuando bajó un poco más, para no prender y apagar a cada rato.
- **Funciona sin internet:** si se cae el wifi o el servidor, el ventilador sigue respondiendo a los sensores.
- **Umbrales a distancia:** se cambian desde la página y el ESP32 los recibe con su siguiente lectura.
- **Avisa lo que pasa:** mucho gas, calor, un sensor que falla o un nodo sin señal.
- **Últimas 24 horas:** gráficos de temperatura y gas, con los momentos en que estuvo encendido el ventilador.

## Cómo correrlo

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m ventila.simular          # opcional: llena la base con una casa inventada
VENTILA_CLAVE=una-clave-tuya uvicorn ventila.api:crear_app --factory --host 0.0.0.0
```

Se abre en `http://localhost:8000`. La clave se pide para agregar habitaciones y cambiar umbrales. Los datos quedan en `ventila.db`, o en el archivo que diga `VENTILA_BASE`, durante 30 días.

## Armar un nodo

| Pieza | Pin del ESP32 |
| --- | --- |
| DHT22 (temperatura y humedad) | 4 |
| MQ-7 (monóxido de carbono) | 34, con divisor de tensión porque el sensor entrega hasta 5 V |
| L298N (ventilador) | 16 y 17 para el sentido, 18 para la velocidad |

1. Instala [MicroPython](https://micropython.org/download/ESP32_GENERIC/) en el ESP32.
2. En la página, usa «Agregar habitación» y copia la clave que aparece.
3. Copia [`configuracion.ejemplo.py`](esp32/configuracion.ejemplo.py) como `configuracion.py` y pon tu wifi, la dirección del servidor y esa clave.
4. Sube al ESP32 `main.py`, `control.py` y `configuracion.py`.

## Cómo está hecho

| Carpeta | Qué hay |
| --- | --- |
| [`esp32`](esp32) | El programa del nodo, en MicroPython. [`control.py`](esp32/control.py) decide el ventilador y se prueba sin la placa |
| [`ventila`](ventila) | API con FastAPI y SQLite. Cada nodo tiene su propia clave |
| [`web`](web) | La página, en JavaScript sin librerías |

La primera versión fue un proyecto de IoT de 2025, con la API sobre Firestore. En 2026 se agregaron la página, las claves, el simulador y las pruebas.

## Pruebas

```bash
pip install -r requirements-pruebas.txt
pytest
npm test
```

## Límites

- **No reemplaza a un detector de monóxido de carbono.** El MQ-7 se lee sin calibrar, por eso el gas aparece sin unidad.
- El programa del ESP32 de esta versión todavía no se probó en la placa. La lógica del ventilador y la API sí tienen pruebas.

## Equipo

Cesar Vera y Christian Mendoza.

Letras: [Architects Daughter](https://fonts.google.com/specimen/Architects+Daughter) y [Archivo Narrow](https://fonts.google.com/specimen/Archivo+Narrow), con licencia OFL.

## Contacto

Cesar Vera: [LinkedIn](https://www.linkedin.com/in/cesar-mateo-vera) o [cesar.vera.andrade@gmail.com](mailto:cesar.vera.andrade@gmail.com).
