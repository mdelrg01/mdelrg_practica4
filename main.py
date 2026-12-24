import os
import sys

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

from src.controller import BolsaController
from src.model import BolsaModel
from src.vista import BolsaView


def main():
    modelo = BolsaModel()
    vista = BolsaView()

    vista.seccion("EJERCICIO 1")
    print("EUR/USD inicial:", modelo.obtener_eur_usd())
    print("Timestamp inicial:", modelo.obtener_timestamp())

    controlador = BolsaController(
        modelo=modelo,
        vista=vista,
        host="localhost",
        puerto=8080,
        intervalo_seg=10,
        umbral_vacios=3,
    )

    controlador.ejecutar_todo_todito(incluir_ej4=True, incluir_ej5=True)


if __name__ == "__main__":
    main()
