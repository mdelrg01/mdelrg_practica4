from pathlib import Path
import sys
from pyspark.sql import SparkSession
from pyspark.streaming import StreamingContext


class BolsaController:
    # Controlador para gestionar el flujo de todos los ejercicios.

    def __init__(self, modelo, vista, host="localhost", puerto=8080, intervalo_seg=10, umbral_vacios=3):
        self.modelo = modelo
        self.vista = vista
        self.host = host
        self.puerto = puerto
        self.intervalo_seg = intervalo_seg
        self.umbral_vacios = umbral_vacios
        #El archivo log es creado para intenetar evitar el eeror de log4j 
        # que aparaece al ejercutar el programa, asi se mantiene el output sin los errores que molestan pero no influyen al funcionamiento.
        ruta_log4j = Path(__file__).resolve().parent.parent / "log4j2.properties"
        # log4j2 ha sido generado con ayuda de un LLM 

        builder = (SparkSession.builder
            .appName("Practica4_MVC_Streaming")
            .master("local[*]")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.pyspark.python", sys.executable)
            .config("spark.pyspark.driver.python", sys.executable)
        )
        if ruta_log4j.exists():
            builder = builder.config("spark.driver.extraJavaOptions",f"-Dlog4j.configurationFile={ruta_log4j.as_uri()}",)

        self.spark = builder.getOrCreate()
        self.spark.conf.set("spark.storage.replication", "1")
        self.spark.sparkContext.setLogLevel("ERROR")

    def ejecutar_todo_todito(self, incluir_ej4=True, incluir_ej5=True):
        self.vista.seccion("EJERCICIO 2")
        # EJ 2: Inicializa el contexto de streaming por micro-lotes y escucha el socket TCP
        ssc = StreamingContext(self.spark.sparkContext, self.intervalo_seg)
        lineas = ssc.socketTextStream(self.host, self.puerto)

        # Ej2: salida cruda del DStream
        self.vista.mostrar_dstream_crudo(lineas)

        # Control de estado para contar micro-lotes vacíos seguidos e imprimir la cabecera del ej3 una sola vez
        estado = {"vacios": 0, "parar": False, "cabecera_ej3_impresa": False}

        # EJ 3 gestiona inactividad, parsea JSON y enriquece datos
        def manejar_rdd(rdd):
            # Cuenta microlotes sin datos y activa el cierre ordenado si se alcanza el umbral
            if rdd.isEmpty():
                estado["vacios"] += 1
                self.vista.estado_inactividad(estado["vacios"], self.umbral_vacios)
                if estado["vacios"] >= self.umbral_vacios:
                    estado["parar"] = True
                return

            # Muestra la sección del Ejercicio 3 solo la primera vez que llegan registros
            estado["vacios"] = 0
            if not estado["cabecera_ej3_impresa"]:
                self.vista.seccion("EJERCICIO 3")
                estado["cabecera_ej3_impresa"] = True

            # EJ3: Aplica esquema, añade timestamp/EUR-USD y acumula el micro-lote en el modelo
            df_lote = self.modelo.procesar_micro_lote(self.spark, rdd)
            self.vista.mostrar_lote_enriquecido(df_lote)

        lineas.foreachRDD(manejar_rdd)
        self._bucle_y_cierre(ssc, estado)

        # tras cerrar el StreamingContext
        # EJ 3: contruye con los micro-lotes procesados un unico DataFrame final
        df_final = self.modelo.construir_dataframe_final(self.spark)
        # EJ 5: Filtra/valida registros (nulos, rangos de precios/volumen, duplicados) si está activado
        df_limpio = self.modelo.limpiar_y_validar(df_final) if incluir_ej5 else None
        # EJ 4: Calcula métricas de sesión (open, high, low, close, volumen) sobre datos limpios o finales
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
