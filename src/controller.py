from pathlib import Path
import sys
from pyspark.sql import SparkSession
from pyspark.streaming import StreamingContext


class BolsaStreamingController:
    """Controlador que gestiona un único flujo de streaming para todos los ejercicios."""

    def __init__(self, modelo, vista, host="localhost", puerto=8080, intervalo_seg=10, umbral_vacios=3):
        self.modelo = modelo
        self.vista = vista
        self.host = host
        self.puerto = puerto
        self.intervalo_seg = intervalo_seg
        self.umbral_vacios = umbral_vacios

        ruta_log4j = Path(__file__).resolve().parent.parent / "log4j2.properties"

        builder = (
            SparkSession.builder
            .appName("Practica4_MVC_Streaming")
            .master("local[*]")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.pyspark.python", sys.executable)
            .config("spark.pyspark.driver.python", sys.executable)
        )

        if ruta_log4j.exists():
            builder = builder.config(
                "spark.driver.extraJavaOptions",
                f"-Dlog4j.configurationFile={ruta_log4j.as_uri()}",
            )

        self.spark = builder.getOrCreate()
        self.spark.conf.set("spark.storage.replication", "1")
        self.spark.sparkContext.setLogLevel("ERROR")

    def ejecutar_todo_en_uno(self, incluir_ej4=True, incluir_ej5=True):
        self.vista.seccion("EJERCICIO 2 - FLUJO SOCKET (PPRINT)")
        ssc = StreamingContext(self.spark.sparkContext, self.intervalo_seg)
        lineas = ssc.socketTextStream(self.host, self.puerto)

        # Ej2: salida cruda del DStream en cada micro-lote
        self.vista.mostrar_dstream_crudo(lineas)

        estado = {"vacios": 0, "parar": False, "cabecera_ej3_impresa": False}

        def manejar_rdd(rdd):
            if rdd.isEmpty():
                estado["vacios"] += 1
                self.vista.estado_inactividad(estado["vacios"], self.umbral_vacios)
                if estado["vacios"] >= self.umbral_vacios:
                    estado["parar"] = True
                return

            estado["vacios"] = 0
            if not estado["cabecera_ej3_impresa"]:
                self.vista.seccion("EJERCICIO 3 - CONSOLIDACION Y ENRIQUECIMIENTO")
                estado["cabecera_ej3_impresa"] = True

            df_lote = self.modelo.procesar_micro_lote(self.spark, rdd)
            self.vista.mostrar_lote_enriquecido(df_lote)

        lineas.foreachRDD(manejar_rdd)
        self._bucle_y_cierre(ssc, estado)

        # Consolidación final tras cerrar el StreamingContext (desde memoria del driver)
        df_final = self.modelo.construir_dataframe_final(self.spark)
        df_limpio = self.modelo.limpiar_y_validar(df_final) if incluir_ej5 else None
        df_sesion = (
            self.modelo.calcular_sesion(df_limpio if df_limpio is not None else df_final)
            if incluir_ej4
            else None
        )

        self.vista.mostrar_resumen_final(df_final, df_limpio=df_limpio, df_sesion=df_sesion)

    def _bucle_y_cierre(self, ssc, estado):
        ssc.start()
        while not estado["parar"]:
            ssc.awaitTerminationOrTimeout(1)
        ssc.stop(stopSparkContext=False, stopGraceFully=True)
        self.vista.mensaje_cierre()
