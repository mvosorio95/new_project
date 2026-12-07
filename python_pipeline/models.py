"""Modelos de datos y utilidades de normalización para proyectos inmobiliarios en RD."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import re
import unicodedata
from typing import Any, Dict


ESTADOS_OBJETIVO_PORTAL = frozenset({
    "en construccion",
    "en planos",
    "pre-venta",
    "preventa",
})


def normalizar_texto(texto: str | None) -> str:
    """Elimina acentos, espacios duplicados y convierte a minúsculas para comparaciones."""
    if not texto:
        return ""
    limpio = " ".join(str(texto).strip().split())
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", limpio)
        if unicodedata.category(c) != "Mn"
    )
    return sin_acentos.lower()


def limpiar_espacios(texto: str | None, valor_defecto: str = "") -> str:
    """Normaliza saltos de línea y espacios en blanco manteniendo mayúsculas originales."""
    if not texto:
        return valor_defecto
    resultado = re.sub(r"\s+", " ", str(texto)).strip()
    return resultado if resultado else valor_defecto


def es_estado_objetivo(estado: str | None) -> bool:
    """Verifica si el estado corresponde a En construcción, En planos o Pre-venta."""
    norm = normalizar_texto(estado)
    if not norm:
        return False
    return any(
        objetivo in norm
        for objetivo in ("en construccion", "construccion", "en planos", "planos", "pre-venta", "preventa")
    )


def estandarizar_estado_obra(estado: str | None) -> str:
    """Mapea variaciones textuales de portales a categorías uniformes."""
    norm = normalizar_texto(estado)
    if not norm:
        return "No especificado"
    if "construccion" in norm or "obra" in norm or "ejecucion" in norm:
        return "En construcción"
    if "plano" in norm:
        return "En planos"
    if "pre-venta" in norm or "preventa" in norm:
        return "Pre-venta"
    if any(k in norm for k in ("listo", "terminado", "entregado", "completado", "disponible")):
        return "Listo"
    return limpiar_espacios(estado, "No especificado")


@dataclass
class ProyectoLead:
    """Representación unificada de un proyecto inmobiliario o fideicomiso activo."""

    Nombre_Proyecto: str
    Ubicacion: str = "República Dominicana"
    Estado_Obra: str = "No especificado"
    Fecha_Entrega_Estimada: str = "No especificada"
    Precio_Desde: str = "No especificado"
    Nombre_Constructora: str = "No especificada"
    Fiduciaria: str = "N/A"
    Tipo_Fideicomiso: str = "N/A"
    Fuente: str = ""
    URL_Proyecto: str = ""
    Telefono_Contacto: str = ""
    Correo_Contacto: str = ""
    Fecha_Extraccion: str = field(
        default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convierte el dataclass en diccionario serializable para Pandas/CSV."""
        return asdict(self)
