# Decide cuándo encender el ventilador. No usa nada del ESP32, así se prueba en la computadora.

MARGEN_TEMP = 0.5
MARGEN_CO = 0.05


class Control:
    # Enciende al pasar un umbral y apaga recién al bajar un poco más, para no prender y apagar a cada rato.

    def __init__(self, temp_umbral=25.0, co_umbral=2000):
        self.temp_umbral = temp_umbral
        self.co_umbral = co_umbral
        self.encendido = False

    def decidir(self, temperatura, co):
        # Si el sensor de temperatura falla (None), el gas sigue mandando.
        calor = temperatura is not None and temperatura > self.temp_umbral
        gas = co > self.co_umbral
        if calor or gas:
            self.encendido = True
        else:
            fresco = temperatura is None or temperatura <= self.temp_umbral - MARGEN_TEMP
            limpio = co <= self.co_umbral * (1 - MARGEN_CO)
            if fresco and limpio:
                self.encendido = False
        return self.encendido
