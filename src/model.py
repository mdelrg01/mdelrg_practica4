from datetime import datetime
import yfinance as yf
from pyspark.sql import Window
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType


class BolsaStreamingModel:
    """Modelo de datos y lógica de negocio para el flujo bursátil."""

    ESQUEMA_JSON = StructType([
        StructField("ticker", StringType(), True),
        StructField("price", DoubleType(), True),
        StructField("high", DoubleType(), True),
        StructField("low", DoubleType(), True),
        StructField("volume", LongType(), True),
    ])

    ESQUEMA_ENRIQUECIDO = StructType(ESQUEMA_JSON.fields + [
        StructField("fecha", StringType(), True),
        StructField("hora", StringType(), True),
        StructField("dia_semana", LongType(), True),
        StructField("eur_usd", DoubleType(), True),
    ])

    def __init__(self):
        # Se consolida en memoria del driver mientras el flujo está activo
        # para no perder bloques tras ssc.stop()
        self.registros_consolidados = []

    # --- Ej1: Enriquecimiento (EUR/USD y tiempo) ---
    @staticmethod
    def obtener_eur_usd():
        try:
            ticker = yf.Ticker("EURUSD=X")
            valor = ticker.fast_info["last_price"]
            return float(valor) if valor is not None else None
        except Exception as exc:
            print(f"[Aviso Modelo] No se pudo obtener EUR/USD: {exc}")
            return None

    @staticmethod
    def obtener_timestamp():
        ahora = datetime.now()
        fecha = ahora.strftime("%Y-%m-%d")
        hora = ahora.strftime("%H:%M:%S")
        dia_semana = int(ahora.weekday())  # 0=lunes ... 6=domingo
        return fecha, hora, dia_semana

    # --- Ej3: Parseo, enriquecimiento y consolidación ---
    def procesar_micro_lote(self, spark, rdd):
        df_lote = spark.read.schema(self.ESQUEMA_JSON).json(rdd)
        fecha, hora, dia_semana = self.obtener_timestamp()
        eur_usd = self.obtener_eur_usd()

        df_enriquecido = (
            df_lote
            .withColumn("fecha", F.lit(fecha))
            .withColumn("hora", F.lit(hora))
            .withColumn("dia_semana", F.lit(dia_semana).cast(LongType()))
            .withColumn("eur_usd", F.lit(eur_usd).cast(DoubleType()))
        )

        # Extrae filas antes de que Spark libere los bloques al detener el contexto
        self.registros_consolidados.extend(df_enriquecido.collect())
        return df_enriquecido

    def construir_dataframe_final(self, spark):
        if not self.registros_consolidados:
            return spark.createDataFrame([], schema=self.ESQUEMA_ENRIQUECIDO)
        return spark.createDataFrame(self.registros_consolidados, schema=self.ESQUEMA_ENRIQUECIDO)

    # --- Ej5 (opcional): Limpieza y validación ---
    @staticmethod
    def limpiar_y_validar(df):
        return (
            df
            .filter(F.col("ticker").isNotNull())
            .filter(F.col("price").isNotNull() & (F.col("price") > 0))
            .filter(F.col("high").isNotNull() & (F.col("high") > 0))
            .filter(F.col("low").isNotNull() & (F.col("low") > 0))
            .filter(F.col("volume").isNotNull() & (F.col("volume") >= 0))
            .filter(F.col("low") <= F.col("high"))
            .dropDuplicates(["ticker", "fecha", "hora", "price", "high", "low", "volume"])
        )

    # --- Ej4 (opcional): Valores de sesión (OHLCV) ---
    @staticmethod
    def calcular_sesion(df):
        df_valido = df.filter(F.col("price").isNotNull())

        w_asc = Window.partitionBy("ticker", "fecha").orderBy(F.col("hora").asc())
        w_desc = Window.partitionBy("ticker", "fecha").orderBy(F.col("hora").desc())

        df_extremos = (
            df_valido
            .withColumn("rn_asc", F.row_number().over(w_asc))
            .withColumn("rn_desc", F.row_number().over(w_desc))
        )

        df_open = (
            df_extremos
            .filter(F.col("rn_asc") == 1)
            .select("ticker", "fecha", F.col("price").alias("open"))
        )
        df_close = (
            df_extremos
            .filter(F.col("rn_desc") == 1)
            .select("ticker", "fecha", F.col("price").alias("close"))
        )

        df_agg = df.groupBy("ticker", "fecha").agg(
            F.max("high").alias("high_sesion"),
            F.min("low").alias("low_sesion"),
            F.sum("volume").alias("volume_total"),
        )

        return (
            df_agg
            .join(df_open, ["ticker", "fecha"], "left")
            .join(df_close, ["ticker", "fecha"], "left")
            .select("ticker", "fecha", "open", "high_sesion", "low_sesion", "close", "volume_total")
        )
