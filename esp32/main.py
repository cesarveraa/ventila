# MicroPython para ESP32 con DHT22, MQ-7 y un ventilador por L298N.
import time

import dht
import machine
import network
import urequests

import configuracion as cfg
from control import Control

ENVIAR_CADA = 10  # segundos
CALENTAR_MQ7 = 120  # el sensor de gas da valores altos al encenderse

sensor = dht.DHT22(machine.Pin(4))
gas = machine.ADC(machine.Pin(34), atten=machine.ADC.ATTN_11DB)
in1 = machine.Pin(16, machine.Pin.OUT, value=0)
in2 = machine.Pin(17, machine.Pin.OUT, value=0)
velocidad = machine.PWM(machine.Pin(18), freq=1000, duty=0)
wifi = network.WLAN(network.STA_IF)
control = Control()


def leer():
    try:
        sensor.measure()
        temperatura, humedad = sensor.temperature(), sensor.humidity()
    except OSError:
        temperatura = humedad = None
    # El promedio de 16 muestras quita el ruido del conversor.
    return temperatura, humedad, sum(gas.read() for _ in range(16)) // 16


def mover(encendido):
    in1.value(1 if encendido else 0)
    velocidad.duty(512 if encendido else 0)


def enviar(temperatura, humedad, co, encendido):
    if not wifi.isconnected():
        wifi.active(True)
        try:
            wifi.connect(cfg.WIFI, cfg.WIFI_CLAVE)
        except OSError:
            pass  # ya se está conectando
        return
    respuesta = None
    try:
        respuesta = urequests.post(
            cfg.SERVIDOR + "/api/lecturas",
            headers={"X-Nodo": cfg.NODO_CLAVE},
            json={"temperatura": temperatura, "humedad": humedad, "co": co, "ventilador": encendido},
            timeout=5,
        )
        if respuesta.status_code == 201:
            umbrales = respuesta.json()
            control.temp_umbral = umbrales["temp_umbral"]
            control.co_umbral = umbrales["co_umbral"]
        else:
            print("El servidor respondió", respuesta.status_code)
    except (OSError, ValueError) as error:
        print("Sin servidor:", error)
    finally:
        if respuesta:
            respuesta.close()


inicio = time.ticks_ms()
ultimo_envio = None
while True:
    temperatura, humedad, co = leer()
    caliente = time.ticks_diff(time.ticks_ms(), inicio) > CALENTAR_MQ7 * 1000
    # El ventilador depende solo del ESP32: sin wifi ni servidor sigue funcionando.
    encendido = control.decidir(temperatura, co if caliente else 0)
    mover(encendido)
    ahora = time.ticks_ms()
    if ultimo_envio is None or time.ticks_diff(ahora, ultimo_envio) >= ENVIAR_CADA * 1000:
        ultimo_envio = ahora
        enviar(temperatura, humedad, co, encendido)
    time.sleep(2)
