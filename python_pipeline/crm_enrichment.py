"""Módulo 3: Unificación, cruce de fuentes, enriquecimiento CRM y exportación a Excel."""

from __future__ import annotations

from datetime import datetime
import logging
import os
from typing import List, Optional

import pandas as pd

from .models import ProyectoLead, estandarizar_estado_obra, normalizar_texto


logger = logging.getLogger("lead_pipeline_rd.crm_enrichment")


COLUMNAS_CRM = [
    "Nombre_Proyecto",
    "Nombre_Constructora",
    "Prioridad_Venta",
    "Termino_Busqueda_LinkedIn",
    "Estado_Obra",
    "Ubicacion",
    "Fecha_Entrega_Estimada",
    "Precio_Desde",
    "Fiduciaria",
    "Tipo_Fideicomiso",
    "Fuente",
    "Telefono_Contacto",
    "Correo_Contacto",
    "URL_Proyecto",
    "Fecha_Extraccion",
]


class LeadCRMEnricher:
    """
    Unifica los resultados de portales inmobiliarios y fiduciarias en un único DataFrame,
    cruza proyectos coincidentes, calcula Prioridad_Venta y Termino_Busqueda_LinkedIn,
    y exporta un libro Excel listo para importar en cualquier CRM comercial.
    """

    @staticmethod
    def calcular_prioridad_venta(estado_obra: str) -> str:
        """
        Asigna prioridad comercial según la fase constructiva:
        - ALTA: En construcción (necesitan materiales, acabados y ferretería de inmediato).
        - MEDIA: En planos o Pre-venta (están cotizando presupuestos e ingeniería de valor).
        - BAJA: Listo / Terminado / Entregado.
        """
        norm = normalizar_texto(estado_obra)
        if "construccion" in norm or "ejecucion" in norm or "obra" in norm:
            return "ALTA"
        if "plano" in norm or "pre-venta" in norm or "preventa" in norm:
            return "MEDIA"
        if any(k in norm for k in ("listo", "terminado", "entregado", "completado")):
            return "BAJA"
        return "MEDIA"

    @staticmethod
    def generar_termino_linkedin(nombre_constructora: str) -> str:
        """Concatena 'Gerente de Compras ' + Nombre_Constructora para prospección en LinkedIn."""
        constructora = str(nombre_constructora or "").strip()
        if not constructora or normalizar_texto(constructora) in {"no especificada", "n/a", "desconocida"}:
            return "Gerente de Compras Constructora República Dominicana"
        return f"Gerente de Compras {constructora}"

    def unificar_y_enriquecer(
        self,
        leads_portales: List[ProyectoLead],
        leads_fiduciarias: List[ProyectoLead],
        df_checkpoint: Optional[pd.DataFrame] = None,
    ) -> pd.DataFrame:
        """
        Combina ambos orígenes de datos en un DataFrame único, deduplica proyectos presentes
        en ambas fuentes enriqueciendo sus campos y agrega las columnas calculadas de CRM.
        """
        registros = [lead.to_dict() for lead in (leads_portales + leads_fiduciarias)]
        df_nuevo = pd.DataFrame(registros)

        if df_checkpoint is not None and not df_checkpoint.empty:
            df = pd.concat([df_checkpoint, df_nuevo], ignore_index=True)
        else:
            df = df_nuevo

        if df.empty:
            logger.warning("No se encontraron registros para procesar en el CRM.")
            return pd.DataFrame(columns=COLUMNAS_CRM)

        # Garantizamos la existencia de todas las columnas esperadas
        for col in COLUMNAS_CRM:
            if col not in df.columns:
                df[col] = ""

        df = df.fillna("")

        # Normalizamos el estado de obra antes de cruzar y calcular prioridades
        df["Estado_Obra"] = df["Estado_Obra"].apply(estandarizar_estado_obra)
        df["_clave_cruce"] = df["Nombre_Proyecto"].apply(normalizar_texto)

        # Cruce inteligente: si un mismo proyecto aparece en Portal + Fiduciaria,
        # fusionamos la información (manteniendo precios del portal + constructora/fiduciaria del fideicomiso)
        df = self._cruzar_duplicados(df)

        # Columnas calculadas solicitadas para prospección CRM
        df["Prioridad_Venta"] = df["Estado_Obra"].apply(self.calcular_prioridad_venta)
        df["Termino_Busqueda_LinkedIn"] = df["Nombre_Constructora"].apply(
            self.generar_termino_linkedin
        )

        # Ordenamos colocando primero prioridad ALTA, luego MEDIA y al final BAJA
        orden_prioridad = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}
        df["_orden"] = df["Prioridad_Venta"].map(orden_prioridad).fillna(3)
        df = df.sort_values(by=["_orden", "Nombre_Constructora", "Nombre_Proyecto"]).drop(
            columns=["_orden", "_clave_cruce"], errors="ignore"
        )

        return df[COLUMNAS_CRM].reset_index(drop=True)

    @staticmethod
    def _es_vacio(valor: str) -> bool:
        norm = normalizar_texto(valor)
        return norm in {"", "n/a", "no especificado", "no especificada", "consultar fideicomiso"}

    def _cruzar_duplicados(self, df: pd.DataFrame) -> pd.DataFrame:
        """Fusiona filas con el mismo proyecto normalizado preservando los datos más completos."""
        if "_clave_cruce" not in df.columns:
            return df

        grupos_fusionados = []
        for clave, grupo in df.groupby("_clave_cruce", sort=False):
            if not clave or len(grupo) == 1:
                grupos_fusionados.append(grupo.iloc[0].to_dict())
                continue

            base = grupo.iloc[0].to_dict()
            fuentes = [str(base.get("Fuente", "")).strip()]

            for _, fila in grupo.iloc[1:].iterrows():
                f_dict = fila.to_dict()
                fuente_extra = str(f_dict.get("Fuente", "")).strip()
                if fuente_extra and fuente_extra not in fuentes:
                    fuentes.append(fuente_extra)

                for campo in (
                    "Nombre_Constructora",
                    "Ubicacion",
                    "Fecha_Entrega_Estimada",
                    "Precio_Desde",
                    "Fiduciaria",
                    "Tipo_Fideicomiso",
                    "Telefono_Contacto",
                    "Correo_Contacto",
                ):
                    if self._es_vacio(str(base.get(campo, ""))) and not self._es_vacio(str(f_dict.get(campo, ""))):
                        base[campo] = f_dict[campo]

                # Priorizamos estado "En construcción" si alguna fuente ya lo reporta en obra
                if base.get("Estado_Obra") != "En construcción" and f_dict.get("Estado_Obra") == "En construcción":
                    base["Estado_Obra"] = "En construcción"

            base["Fuente"] = " + ".join(f for f in fuentes if f)
            grupos_fusionados.append(base)

        return pd.DataFrame(grupos_fusionados)

    def exportar_excel(
        self,
        df: pd.DataFrame,
        directorio_salida: str = ".",
        fecha_actual: Optional[str] = None,
    ) -> str:
        """
        Exporta el DataFrame unificado a `Leads_Obras_Activas_RD_[FECHA_ACTUAL].xlsx`
        con hojas adicionales de resumen por constructora y filtros automáticos.
        """
        fecha_str = fecha_actual or datetime.now().strftime("%Y-%m-%d")
        nombre_archivo = f"Leads_Obras_Activas_RD_{fecha_str}.xlsx"
        os.makedirs(directorio_salida, exist_ok=True)
        ruta_salida = os.path.join(directorio_salida, nombre_archivo)

        with pd.ExcelWriter(ruta_salida, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Leads_CRM", index=False)

            # Hoja auxiliar: Agrupación por constructora para asignación a ejecutivos de cuenta
            if not df.empty:
                resumen_const = (
                    df.groupby(["Nombre_Constructora", "Prioridad_Venta"], as_index=False)
                    .agg(
                        Proyectos_Activos=("Nombre_Proyecto", "count"),
                        Termino_Busqueda_LinkedIn=("Termino_Busqueda_LinkedIn", "first"),
                        Ubicaciones=("Ubicacion", lambda s: ", ".join(sorted({x for x in s if x}))),
                    )
                    .sort_values(by=["Prioridad_Venta", "Proyectos_Activos"], ascending=[True, False])
                )
                resumen_const.to_excel(writer, sheet_name="Resumen_Constructoras", index=False)

            # Ajuste automático de ancho de columnas y autofiltro
            for sheet_name, worksheet in writer.sheets.items():
                for col_cells in worksheet.columns:
                    max_len = max(
                        (len(str(cell.value)) if cell.value is not None else 0)
                        for cell in col_cells
                    )
                    col_letter = col_cells[0].column_letter
                    worksheet.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 52)
                if worksheet.max_row > 1:
                    worksheet.auto_filter.ref = worksheet.dimensions

        logger.info("Archivo CRM exportado exitosamente en: %s (%d leads)", ruta_salida, len(df))
        return ruta_salida
