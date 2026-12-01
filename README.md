# HexapodSpider – Innovation Lab UG

Documentación y código del robot araña (hexápodo de 6 patas, 3 servos por pata) controlado desde una Raspberry Pi con dos placas PCA9685.

## Estructura

```
.
├── README.md
├── requirements.txt
├── calibracion_servos.json           # TUS ángulos (se crea solo; no se sube a git)
├── spider_control/                   # el programa del robot
│   ├── main.py                       # arranca: neutral -> caminar -> neutral
│   ├── control.py                    # control interactivo por consola (w/a/s/d, h = saludar)
│   ├── gaits.py                      # marcha trípode, giros, posturas
│   ├── leg.py                        # clase Leg (coxa, fémur, tibia)
│   ├── config.py                     # canales, direcciones I2C, calibración
│   └── pca_manager.py                # acceso a las dos placas PCA9685
├── tools/
│   ├── calibrar_servos.py            # calibración guiada de los 18 servos, pata por pata
│   └── ver_angulos.py                # muestra los ángulos que usa el robot (sin hardware)
└── docs/
    ├── hardware.md                   # placas, direcciones I2C, cableado, canales
    └── calibracion.md                # cómo calibrar y probar las patas
```

## Cómo se conectan los archivos

```
main.py
  ├─ pca_manager.PCAManager ──> config (direcciones, resolve_channel)
  ├─ leg.Leg                ──> config (LEG_CHANNELS, SERVO_CALIBRATION)
  └─ gaits                  ──> config (SERVO_CALIBRATION)

config.py ──(lee al arrancar)──> calibracion_servos.json (raíz del proyecto)
tools/calibrar_servos.py ──(escribe)──> calibracion_servos.json (raíz del proyecto)
```

El robot **no** guarda los ángulos de reposo en el código: los lee del JSON que genera la herramienta de calibración. Si recalibras, basta con volver a ejecutar `main.py`.

## Instalación en la Raspberry Pi

Raspberry Pi OS (Bookworm) protege el Python del sistema, así que se usa un entorno virtual:

```bash
sudo raspi-config                 # Interface Options -> I2C -> habilitar
git clone https://github.com/adolfojolon/HexapodSpider_InnovationLab-UG.git
cd HexapodSpider_InnovationLab-UG
python3 -m venv ~/venv
source ~/venv/bin/activate        # repetir en cada terminal nueva
pip install -r requirements.txt
sudo i2cdetect -y 1               # deben aparecer 40, 42 y 70
```

## Uso

```bash
source ~/venv/bin/activate

# 1. Calibrar (guarda calibracion_servos.json en la raíz del proyecto)
python3 tools/calibrar_servos.py

# 2. Ver los ángulos que usará el robot (no mueve nada)
python3 tools/ver_angulos.py

# 3. Probar el robot (con el cuerpo en el aire la primera vez)
cd spider_control
python3 main.py       # guion fijo: neutral, 2 pasos, neutral
python3 control.py    # interactivo: w/s adelante-atrás, a/d giro, h saludar, n neutral, p ángulos, q salir
```

## Hardware

Dos placas PCA9685 en el mismo bus I2C:

- **Placa 1, `0x42`**: patas izquierdas L1-L3 (canales 0-8).
- **Placa 2, `0x40`**: patas derechas R1-R3 (canales físicos 0-8, lógicos 16-24).

## Estado y pendientes

- Calibrar los 18 servos con `python3 tools/calibrar_servos.py`. El JSON se crea solo, con las 18 claves en 90, y el calibrador avisa si un ángulo deja sin margen a la marcha.
- Mantén los neutrales lejos de 0 y 180: la coxa necesita margen a ambos lados y el servo puede forzarse contra su tope. Si el calibrador avisa, reposiciona el brazo (horn) para que la pose de pie quede cerca de 90.
- La alimentación de los servos debe ser una fuente externa de 5 V con varios amperios, con GND común con la Pi. Con 18 servos, 3 A o más como referencia.
- Suposiciones a confirmar con el robot: las patas L están en la placa 1 y las R en la 2, con `invert` solo en las R, y "levantar" es bajar el fémur 30° y subir la tibia 40° (`gaits.py`). Con el comando `t` del calibrador se prueba el levantado de cada pata; si va al revés, se invierte el signo de `FEMUR_LIFT_DELTA` o `TIBIA_LIFT_DELTA`.

Ver `docs/hardware.md` y `docs/calibracion.md` para el detalle.
