from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import (
    String, Integer, Float, Boolean, DateTime, Text, ForeignKey, Enum as SAEnum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.database import Base

# Zona horaria de Argentina
TZ_AR = ZoneInfo("America/Argentina/Buenos_Aires")


def now_ar() -> datetime:
    return datetime.now(TZ_AR)


class TipoMovimiento(str, enum.Enum):
    INGRESO = "ingreso"
    EGRESO = "egreso"


class Socio(Base):
    """Socios / miembros de la cooperadora."""
    __tablename__ = "socios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    
    # Datos personales
    cargo: Mapped[str] = mapped_column(String(100), default="")          # cargo en la cooperadora
    nombre: Mapped[str] = mapped_column(String(100))
    apellido: Mapped[str] = mapped_column(String(100))
    dni: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    domicilio: Mapped[str] = mapped_column(String(255), default="")
    celular: Mapped[str] = mapped_column(String(30), default="")
    
    es_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)

    # Relaciones
    movimientos: Mapped[list["Movimiento"]] = relationship(back_populates="usuario")
    mensajes_enviados: Mapped[list["Mensaje"]] = relationship(
        back_populates="remitente", foreign_keys="Mensaje.remitente_id"
    )
    mensajes_recibidos: Mapped[list["Mensaje"]] = relationship(
        back_populates="destinatario", foreign_keys="Mensaje.destinatario_id"
    )

    @property
    def nombre_completo(self) -> str:
        return f"{self.apellido}, {self.nombre}"


class Caja(Base):
    """Cajas / cuentas de la cooperadora."""
    __tablename__ = "cajas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True)
    descripcion: Mapped[str] = mapped_column(String(255), default="")
    saldo_inicial: Mapped[float] = mapped_column(Float, default=0.0)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)

    movimientos: Mapped[list["Movimiento"]] = relationship(back_populates="caja")

    @property
    def saldo_actual(self) -> float:
        """Calcula el saldo actual: saldo_inicial + ingresos - egresos."""
        total_ingresos = sum(m.monto for m in self.movimientos if m.tipo == TipoMovimiento.INGRESO)
        total_egresos = sum(m.monto for m in self.movimientos if m.tipo == TipoMovimiento.EGRESO)
        return round(self.saldo_inicial + total_ingresos - total_egresos, 2)


class Movimiento(Base):
    """Movimientos de caja (ingresos y egresos). Debe / Haber."""
    __tablename__ = "movimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    caja_id: Mapped[int] = mapped_column(ForeignKey("cajas.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    
    tipo: Mapped[TipoMovimiento] = mapped_column(SAEnum(TipoMovimiento))
    monto: Mapped[float] = mapped_column(Float)
    concepto: Mapped[str] = mapped_column(String(255))
    observaciones: Mapped[str] = mapped_column(Text, default="")
    
    # Debe y Haber explícitos para claridad contable
    debe: Mapped[float] = mapped_column(Float, default=0.0)   # entrada de dinero
    haber: Mapped[float] = mapped_column(Float, default=0.0)  # salida de dinero
    
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)

    caja: Mapped["Caja"] = relationship(back_populates="movimientos")
    usuario: Mapped["Socio"] = relationship(back_populates="movimientos")


class Mensaje(Base):
    """Chat / mensajería interna entre administración y socios."""
    __tablename__ = "mensajes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    remitente_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    destinatario_id: Mapped[int | None] = mapped_column(ForeignKey("socios.id"), nullable=True)
    # Si destinatario_id es None → mensaje general / broadcast
    
    asunto: Mapped[str] = mapped_column(String(200), default="")
    contenido: Mapped[str] = mapped_column(Text)
    requiere_respuesta: Mapped[bool] = mapped_column(Boolean, default=False)
    leido: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)

    remitente: Mapped["Socio"] = relationship(
        back_populates="mensajes_enviados", foreign_keys=[remitente_id]
    )
    destinatario: Mapped["Socio | None"] = relationship(
        back_populates="mensajes_recibidos", foreign_keys=[destinatario_id]
    )
    respuestas: Mapped[list["RespuestaMensaje"]] = relationship(back_populates="mensaje")


class RespuestaMensaje(Base):
    """Respuestas de los socios a los mensajes."""
    __tablename__ = "respuestas_mensaje"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    mensaje_id: Mapped[int] = mapped_column(ForeignKey("mensajes.id"))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    contenido: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)

    mensaje: Mapped["Mensaje"] = relationship(back_populates="respuestas")
    socio: Mapped["Socio"] = relationship()


class EventoCalendario(Base):
    """Eventos del calendario de la cooperadora."""
    __tablename__ = "eventos_calendario"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    titulo: Mapped[str] = mapped_column(String(200))
    descripcion: Mapped[str] = mapped_column(Text, default="")
    fecha_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_fin: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    todo_el_dia: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_por_id: Mapped[int] = mapped_column(ForeignKey("socios.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ar)

    creado_por: Mapped["Socio"] = relationship()
