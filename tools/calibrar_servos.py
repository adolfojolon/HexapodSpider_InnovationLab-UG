"""Calibracion guiada de los 18 servos, por consola (sin entorno grafico).

Recorre los servos en orden, pata por pata (coxa, femur, tibia), y guarda el
angulo de reposo en calibracion_servos.json (raiz del proyecto).

Uso:
    python3 tools/calibrar_servos.py

Comandos (en cada servo):
    90        angulo absoluto 0-180: mueve el servo ahi
    +  -      sube / baja 1 grado          (+5  -5  para saltos de 5)
    g         guarda el angulo y pasa al siguiente servo
    n         siguiente servo sin guardar  | b  servo anterior
    j 7       salta al servo numero 7      | l  lista los 18 angulos guardados
    t         prueba el levantado de la pata actual (necesita los 3 servos de
              esa pata ya calibrados)
    o         apaga el canal (sin senal)   | q  salir

Los angulos que guarda son FISICOS (lo que recibe el servo). En las patas
derechas el programa del robot los invierte solo; aqui no hay que pensarlo.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spider_control"))

import config
import gaits
from config import LEG_NAMES, LEG_CHANNELS, JOINTS, servo_key, resolve_channel
from leg import Leg
from pca_manager import PCAManager

# Servos en el orden en que se calibran: pata por pata, coxa -> femur -> tibia.
SERVOS = [(leg, joint) for leg in LEG_NAMES for joint in JOINTS]


def logico(leg, fisico):
    """Angulo fisico -> angulo logico (en las patas derechas se invierte)."""
    return 180 - fisico if leg.startswith("R") else fisico


def avisos(leg, joint, fisico):
    """Problemas que tendria la marcha con este angulo de reposo."""
    n = logico(leg, fisico)
    out = []
    if fisico <= 5 or fisico >= 175:
        out.append("esta pegado al tope del servo (puede zumbar y calentarse); "
                   "reposiciona el brazo (horn) para que quede mas cerca de 90")
    if joint == "coxa":
        lo, hi = n - gaits.COXA_SWING, n + gaits.COXA_SWING
        if lo < 0 or hi > 180:
            out.append(f"la marcha mueve la coxa de {lo} a {hi} (logico) y se sale de 0-180: "
                       f"el paso quedaria recortado")
    else:
        d = gaits.FEMUR_LIFT_DELTA if joint == "femur" else gaits.TIBIA_LIFT_DELTA
        if not 0 <= n + d <= 180:
            out.append(f"al levantar la pata el {joint} iria a {n + d} (logico), fuera de 0-180: "
                       f"no podra levantarse bien")
    return out


class Calibrador:
    def __init__(self):
        self.pca = PCAManager()
        self.saved = config.read_saved()
        for k in config.all_servo_keys():          # completa lo que falte
            self.saved.setdefault(k, 90)
        config.write_saved(self.saved)

    # --- utilidades ---
    def info(self, i):
        leg, joint = SERVOS[i]
        ch = LEG_CHANNELS[leg][joint]
        placa, fis = resolve_channel(ch)
        n_placa = 1 if placa == "A" else 2
        addr = config.PCA_ADDR_1 if placa == "A" else config.PCA_ADDR_2
        return leg, joint, ch, n_placa, addr, fis, servo_key(ch)

    def placa_disponible(self, ch):
        return resolve_channel(ch)[0] == "A" or self.pca.pca_b is not None

    def mover(self, ch, fisico):
        self.pca.set_angle_logical(ch, max(0, min(180, fisico)))

    def listar(self):
        print(f"\n{'#':>2} {'Pata':4} {'Art.':6} {'Placa':5} {'Can':>3}  guardado")
        for i in range(len(SERVOS)):
            leg, joint, ch, n_placa, addr, fis, key = self.info(i)
            print(f"{i + 1:>2} {leg:4} {joint:6} {n_placa:^5} {fis:>3}  {self.saved[key]:>3}")

    def probar_levantado(self, leg_name):
        """Pone la pata en su neutral guardado y la levanta/baja con la marcha."""
        config.reload_calibration()
        leg = Leg(self.pca, leg_name)
        print(f"Poniendo {leg_name} en su neutral guardado...")
        leg.go_neutral()
        time.sleep(1.5)
        print("Levantando...")
        gaits.lift_leg({leg_name: leg}, [leg_name])
        time.sleep(1)
        print("Bajando...")
        gaits.lower_leg({leg_name: leg}, [leg_name])
        print("Hecho. Si la pata se hundio en vez de levantarse, invierte el signo de\n"
              "FEMUR_LIFT_DELTA o TIBIA_LIFT_DELTA en spider_control/gaits.py.")

    # --- un servo ---
    def calibrar(self, i):
        """Devuelve el indice del siguiente servo, o None para salir."""
        leg, joint, ch, n_placa, addr, fis, key = self.info(i)
        print(f"\n=== Servo {i + 1}/{len(SERVOS)}: {leg} {joint} "
              f"| placa {n_placa} ({hex(addr) if addr else '?'}), canal {fis} ===")
        if not self.placa_disponible(ch):
            print(f"AVISO: no hay placa {n_placa} conectada; se salta este servo.")
            return i + 1
        angulo = self.saved[key]
        self.mover(ch, angulo)
        print(f"Angulo actual: {angulo}   (comandos: numero, +, -, +5, g, n, b, j N, l, t, o, q)")
        while True:
            e = input(">> ").strip().lower()
            if e == "q":
                return None
            if e == "g":
                self.saved[key] = angulo
                config.write_saved(self.saved)
                print(f"Guardado {key} = {angulo}")
                for a in avisos(leg, joint, angulo):
                    print(f"  AVISO: {a}")
                return i + 1
            if e == "n":
                return i + 1
            if e == "b":
                return max(0, i - 1)
            if e == "l":
                self.listar()
            elif e == "o":
                self._apagar(ch)
                print("Canal apagado.")
            elif e == "t":
                self.probar_levantado(leg)
                self.mover(ch, angulo)
            elif e.startswith("j"):
                try:
                    destino = int(e[1:])
                    if not 1 <= destino <= len(SERVOS):
                        raise ValueError
                    return destino - 1
                except ValueError:
                    print(f"Uso: j <numero 1-{len(SERVOS)}>")
            else:
                try:
                    if e and e[0] in "+-":
                        paso = int(e[1:]) if len(e) > 1 else 1
                        nuevo = angulo + (paso if e[0] == "+" else -paso)
                    else:
                        nuevo = int(e)
                    angulo = max(0, min(180, nuevo))
                    self.mover(ch, angulo)
                    print(f"Angulo actual: {angulo}")
                except ValueError:
                    print("Comando no valido.")

    def _apagar(self, ch):
        placa, fis = resolve_channel(ch)
        pca = self.pca.pca_a if placa == "A" else self.pca.pca_b
        if pca is not None:
            pca.channels[fis].duty_cycle = 0

    def correr(self):
        print(f"Archivo: {config.CALIBRATION_FILE}")
        print("Calibra con la arana EN EL AIRE. Cada servo salta a su angulo guardado.")
        i = 0
        try:
            while i is not None and i < len(SERVOS):
                i = self.calibrar(i)
        except KeyboardInterrupt:
            print("\nInterrumpido.")
        finally:
            self.pca.release_all()
        self.listar()
        print(f"\nGuardado en {config.CALIBRATION_FILE}")


if __name__ == "__main__":
    Calibrador().correr()
