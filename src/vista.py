class BolsaStreamingView:
    """Vista encargada de la salida por consola."""

    @staticmethod
    def seccion(titulo):
        print(f"\n=== {titulo} ===")

    @staticmethod
    def mostrar_dstream_crudo(dstream, num_elementos=10):
        dstream.pprint(num=num_elementos)

    @staticmethod
    def mostrar_lote_enriquecido(df_lote, filas=10):
        df_lote.show(filas, truncate=False)

    @staticmethod
    def estado_inactividad(vacios, umbral):
        print(f"Micro-lote vacío ({vacios}/{umbral})")

    @staticmethod
    def mostrar_resumen_final(df_final, df_limpio=None, df_sesion=None):
        print("\n=== RESUMEN CONSOLIDADO (EJERCICIO 3) ===")
        print(f"Total registros consolidados: {df_final.count()}")
        df_final.show(20, truncate=False)

        if df_limpio is not None:
            print("\n=== EJERCICIO 5 - LIMPIEZA Y VALIDACION ===")
            print(f"Total registros válidos tras limpieza: {df_limpio.count()}")
            df_limpio.show(20, truncate=False)

        if df_sesion is not None:
            print("\n=== EJERCICIO 4 - VALORES DE SESION ===")
            df_sesion.show(truncate=False)

    @staticmethod
    def mensaje_cierre():
        print("\nFlujo detenido de forma ordenada por inactividad.")
