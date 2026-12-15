from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, date
from ..database import get_db
from ..models.venta import Venta, ItemVenta, Pago
from ..models.producto import Producto
from ..models.usuario import Usuario
from ..models.cliente import Cliente
from ..models.fiado import Fiado
from passlib.context import CryptContext

router = APIRouter(prefix="/ventas", tags=["Ventas"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class ItemVentaSchema(BaseModel):
    producto_id: int
    cantidad: float
    precio_unitario: float
    descuento: float = 0
    es_departamento: bool = False  # True para 930/1003/7/balanza/manual — no descuenta stock

class PagoSchema(BaseModel):
    metodo: str
    monto: float

class VentaCrear(BaseModel):
    usuario_id: int
    cliente_id: Optional[int] = None
    items: List[ItemVentaSchema]
    pagos: List[PagoSchema]
    descuento: float = 0
    recargo: float = 0
    origen: str = "mostrador"  # mostrador | celular | delivery

class AnularVentaSchema(BaseModel):
    motivo: str
    password_admin: str
    usuario_id: int

@router.post("/")
def crear_venta(datos: VentaCrear, db: Session = Depends(get_db)):
    subtotal = sum(i.cantidad * i.precio_unitario - i.descuento for i in datos.items)
    total = subtotal - datos.descuento + datos.recargo

    # Número de venta único
    ultima = db.query(Venta).order_by(Venta.id.desc()).first()
    ultimo_num = int(ultima.numero) if ultima and ultima.numero.isdigit() else 0
    numero = f"{ultimo_num + 1:04d}"

    venta = Venta(
        numero=numero,
        usuario_id=datos.usuario_id,
        cliente_id=datos.cliente_id,
        subtotal=subtotal,
        descuento=datos.descuento,
        recargo=datos.recargo,
        total=total,
        origen=datos.origen,
        fecha=datetime.now()
    )
    db.add(venta)
    db.flush()

    # Registrar items y descontar stock
    for item in datos.items:
        iv = ItemVenta(
            venta_id=venta.id,
            producto_id=item.producto_id,
            cantidad=item.cantidad,
            precio_unitario=item.precio_unitario,
            descuento=item.descuento,
            subtotal=item.cantidad * item.precio_unitario - item.descuento
        )
        db.add(iv)
        if not item.es_departamento:
            p = db.query(Producto).filter(Producto.id == item.producto_id).first()
            if p:
                stock_nuevo = float(p.stock_actual) - item.cantidad
                if stock_nuevo < 0:
                    stock_nuevo = 0
                p.stock_actual = stock_nuevo

    # Registrar pagos — CORREGIDO: el bloque de fiado va DENTRO del for
    for pago in datos.pagos:
        pg = Pago(venta_id=venta.id, metodo=pago.metodo, monto=pago.monto)
        db.add(pg)

        # Si el método es fiado, registrar la deuda al cliente
        if pago.metodo.lower() == "fiado" and datos.cliente_id:
            cliente = db.query(Cliente).filter(Cliente.id == datos.cliente_id).first()
            if cliente:
                limite = float(cliente.limite_credito or 0)
                deuda_actual = float(cliente.deuda_actual or 0)
                if limite > 0 and deuda_actual + float(pago.monto) > limite:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Límite de crédito superado. Límite: ${limite:,.0f} | Deuda actual: ${deuda_actual:,.0f}".replace(",", ".")
                    )
                # Actualizar deuda_actual (campo correcto del modelo)
                cliente.deuda_actual = deuda_actual + float(pago.monto)

                # Crear registro en tabla fiados
                fiado = Fiado(
                    cliente_id=datos.cliente_id,
                    venta_id=venta.id,
                    monto=pago.monto,
                    saldo=pago.monto,
                    estado="pendiente"
                )
                db.add(fiado)

    db.commit()
    db.refresh(venta)
    return {
        "mensaje": "Venta registrada",
        "id": venta.id,
        "numero": venta.numero,
        "total": float(venta.total)
    }

@router.get("/por-producto")
def ventas_por_producto(producto_id: int, fecha: str = None, db: Session = Depends(get_db)):
    from datetime import date, time
    q = db.query(ItemVenta).filter(ItemVenta.producto_id == producto_id)
    if fecha:
        try:
            d = date.fromisoformat(fecha)
        except Exception:
            raise HTTPException(status_code=400, detail="fecha inválida, usar YYYY-MM-DD")
        desde = datetime.combine(d, time.min)
        hasta = datetime.combine(d, time.max)
        q = q.join(Venta).filter(Venta.fecha >= desde, Venta.fecha <= hasta, Venta.estado != 'anulada')
    else:
        from datetime import date as dt
        hoy = dt.today()
        desde = datetime.combine(hoy, time.min)
        hasta = datetime.combine(hoy, time.max)
        q = q.join(Venta).filter(Venta.fecha >= desde, Venta.fecha <= hasta, Venta.estado != 'anulada')
    items = q.all()
    total_pesos = sum(float(i.subtotal) for i in items)
    return { "producto_id": producto_id, "fecha": fecha or str(dt.today()), "total_pesos": round(total_pesos, 2), "tickets": len(items) }

@router.get("/buscar-por-nombre")
def buscar_ventas_por_nombre(nombre: str, dias: int = 30, db: Session = Depends(get_db)):
    """Busca todos los tickets donde se vendió un producto por nombre (búsqueda parcial)."""
    from datetime import date as dt, time, timedelta
    desde = datetime.combine(dt.today() - timedelta(days=dias), time.min)
    productos = db.query(Producto).filter(Producto.nombre.ilike(f'%{nombre}%')).all()
    if not productos:
        return {"nombre": nombre, "resultados": [], "total_tickets": 0}
    ids = [p.id for p in productos]
    items = db.query(ItemVenta, Venta, Producto).join(
        Venta, ItemVenta.venta_id == Venta.id
    ).join(
        Producto, ItemVenta.producto_id == Producto.id
    ).filter(
        ItemVenta.producto_id.in_(ids),
        Venta.fecha >= desde,
        Venta.estado != 'anulada'
    ).order_by(Venta.fecha.desc()).limit(100).all()
    # Batch-load usuarios para evitar N+1 queries
    u_ids = {v.usuario_id for _, v, _ in items if v.usuario_id}
    usuarios = {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_(list(u_ids))).all()} if u_ids else {}
    resultados = []
    for item, venta, prod in items:
        cajero = usuarios.get(venta.usuario_id, "")
        resultados.append({
            "ticket": venta.numero,
            "fecha":  venta.fecha.strftime("%Y-%m-%d"),
            "hora":   venta.fecha.strftime("%H:%M"),
            "cajero": cajero,
            "producto": prod.nombre,
            "cantidad": float(item.cantidad),
            "precio":   float(item.precio_unitario),
            "subtotal": float(item.subtotal),
        })
    return {"nombre": nombre, "dias": dias, "total_tickets": len(resultados), "resultados": resultados}

@router.get("/mas-vendidos")
def mas_vendidos(fecha: str = None, limite: int = 10, db: Session = Depends(get_db)):
    from datetime import date as dt, time
    from collections import defaultdict
    if fecha:
        try: d = date.fromisoformat(fecha)
        except Exception: raise HTTPException(status_code=400, detail="fecha inválida")
        desde = datetime.combine(d, time.min)
        hasta = datetime.combine(d, time.max)
    else:
        hoy = dt.today()
        desde = datetime.combine(hoy, time.min)
        hasta = datetime.combine(hoy, time.max)
    ventas_ids = [v.id for v in db.query(Venta).filter(
        Venta.fecha >= desde, Venta.fecha <= hasta, Venta.estado == 'completada').all()]
    if not ventas_ids:
        return []
    items = db.query(ItemVenta, Producto).join(
        Producto, ItemVenta.producto_id == Producto.id
    ).filter(ItemVenta.venta_id.in_(ventas_ids)).all()
    totales = defaultdict(lambda: {'nombre':'', 'cantidad':0.0, 'total':0.0})
    for item, prod in items:
        totales[prod.id]['nombre'] = prod.nombre
        totales[prod.id]['cantidad'] += float(item.cantidad)
        totales[prod.id]['total'] += float(item.subtotal)
    return sorted(
        [{'producto_id':k,'nombre':v['nombre'],'cantidad':round(v['cantidad'],2),'total':round(v['total'],2)}
         for k,v in totales.items()],
        key=lambda x: x['total'], reverse=True
    )[:limite]

@router.get("/por-fecha")
def ventas_por_fecha(fecha: str, db: Session = Depends(get_db)):
    """Ventas de un día. fecha=YYYY-MM-DD"""
    from datetime import date, time
    try:
        d = date.fromisoformat(fecha)
    except Exception:
        raise HTTPException(status_code=400, detail="fecha inválida, usar YYYY-MM-DD")
    desde = datetime.combine(d, time.min)
    hasta = datetime.combine(d, time.max)
    ventas = db.query(Venta).filter(
        Venta.fecha >= desde,
        Venta.fecha <= hasta
    ).order_by(Venta.fecha.asc()).all()
    result = []
    for v in ventas:
        metodo = v.pagos[0].metodo if v.pagos else "efectivo"
        cajero = v.usuario.nombre if v.usuario else ""
        result.append({
            "id": v.id,
            "numero": v.numero,
            "hora": v.fecha.strftime("%H:%M"),
            "cajero": cajero,
            "total": float(v.total),
            "metodo": metodo,
            "estado": v.estado,
        })
    return result

@router.get("/")
def listar_ventas(db: Session = Depends(get_db)):
    ventas = db.query(Venta).order_by(Venta.fecha.desc()).limit(50).all()
    resultado = []
    for v in ventas:
        metodo = v.pagos[0].metodo if v.pagos else "efectivo"
        resultado.append({
            "id": v.id,
            "numero": v.numero,
            "total": float(v.total),
            "estado": v.estado,
            "metodo_pago": metodo,
            "fecha": str(v.fecha)
        })
    return resultado

@router.get("/{id}")
def obtener_venta(id: int, db: Session = Depends(get_db)):
    v = db.query(Venta).filter(Venta.id == id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    return v

@router.get("/{id}/detalle")
def detalle_venta(id: int, db: Session = Depends(get_db)):
    v = db.query(Venta).filter(Venta.id == id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    items = []
    for item in v.items:
        p = db.query(Producto).filter(Producto.id == item.producto_id).first()
        nombre = p.nombre if p else f"Producto #{item.producto_id}"
        items.append({
            "nombre": nombre,
            "cantidad": float(item.cantidad),
            "precio_unitario": float(item.precio_unitario),
            "descuento": float(item.descuento),
            "subtotal": float(item.subtotal),
        })
    metodo = v.pagos[0].metodo if v.pagos else "efectivo"
    return {
        "id": v.id,
        "numero": v.numero,
        "total": float(v.total),
        "descuento": float(v.descuento or 0),
        "recargo": float(v.recargo or 0),
        "fecha": str(v.fecha),
        "estado": v.estado,
        "metodo_pago": metodo,
        "items": items,
        "pagos": [{"metodo": p.metodo, "monto": float(p.monto)} for p in v.pagos],
    }

@router.post("/{id}/anular")
def anular_venta(id: int, datos: AnularVentaSchema, db: Session = Depends(get_db)):
    venta = db.query(Venta).filter(Venta.id == id).first()
    if not venta:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    if venta.estado == "anulada":
        raise HTTPException(status_code=400, detail="La venta ya está anulada")

    # Verificar contraseña del admin
    usuario = db.query(Usuario).filter(
        Usuario.id == datos.usuario_id,
        Usuario.rol.in_(["admin", "encargado"]),
        Usuario.activo == True
    ).first()
    if not usuario:
        raise HTTPException(status_code=403, detail="Usuario no tiene permisos para anular")
    if not pwd_context.verify(datos.password_admin, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Contraseña incorrecta")

    # Devolver stock (excluye departamentos carnicería/fiambrería que nunca descontaron stock)
    DEPT_SIN_STOCK = {3, 11}
    for item in venta.items:
        if item.producto_id in DEPT_SIN_STOCK:
            continue
        producto = db.query(Producto).filter(Producto.id == item.producto_id).first()
        if producto:
            producto.stock_actual = float(producto.stock_actual) + float(item.cantidad)

    # Revertir deuda del cliente si había fiado
    for pago in venta.pagos:
        if pago.metodo.lower() == "fiado" and venta.cliente_id:
            fiado = db.query(Fiado).filter(
                Fiado.venta_id == venta.id,
                Fiado.cliente_id == venta.cliente_id
            ).first()
            cliente = db.query(Cliente).filter(Cliente.id == venta.cliente_id).first()
            if cliente:
                # Usar el saldo pendiente del fiado, no el monto original del pago
                monto_pendiente = float(fiado.saldo) if fiado else float(pago.monto)
                cliente.deuda_actual = max(0, float(cliente.deuda_actual or 0) - monto_pendiente)
            if fiado:
                fiado.estado = "anulado"
                fiado.saldo = 0

    # Revertir puntos del cliente si los tiene
    if venta.cliente_id:
        cliente = db.query(Cliente).filter(Cliente.id == venta.cliente_id).first()
        if cliente:
            puntos_a_quitar = int(float(venta.total) // 100)
            if puntos_a_quitar > 0:
                cliente.puntos = max(0, float(cliente.puntos or 0) - puntos_a_quitar)

    venta.estado = "anulada"
    db.commit()

    return {
        "mensaje": f"Venta {venta.numero} anulada correctamente",
        "motivo": datos.motivo,
        "total": float(venta.total or 0)
    }


# ── RESET DE VENTAS ───────────────────────────────────────────────────────────
class ResetVentasSchema(BaseModel):
    pin: str

@router.post("/reset-ventas")
def reset_ventas(datos: ResetVentasSchema, db: Session = Depends(get_db)):
    if datos.pin != "1722":
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="PIN incorrecto")

    from ..models.caja_turno import CajaTurno
    from ..models.sesion_log import SesionLog
    from ..models.auditoria import RegistroBorrados
    from ..models.gasto import Gasto
    from sqlalchemy import text

    # Contar antes de borrar
    cant_ventas  = db.query(Venta).count()
    cant_items   = db.query(ItemVenta).count()
    cant_pagos   = db.query(Pago).count()
    cant_turnos  = db.query(CajaTurno).count()
    cant_ses     = db.query(SesionLog).count()

    from ..models.fiado import Fiado, PagoFiado

    # Borrar en orden por foreign keys
    db.query(RegistroBorrados).delete()
    db.query(PagoFiado).delete()
    db.query(Fiado).delete()
    db.query(Pago).delete()
    db.query(ItemVenta).delete()
    db.query(Venta).delete()
    db.query(CajaTurno).delete()
    db.query(SesionLog).delete()
    db.query(Gasto).delete()
    # Resetear deuda de todos los clientes
    db.query(Cliente).update({"deuda_actual": 0})

    # Resetear contadores autoincrementales
    for tabla in ["ventas", "items_venta", "pagos", "caja_turnos", "sesion_logs", "gastos", "registro_borrados", "fiados", "pagos_fiado"]:
        try:
            db.execute(text(f"DELETE FROM sqlite_sequence WHERE name='{tabla}'"))
        except Exception:
            pass

    db.commit()

    return {
        "mensaje": "Datos de ventas eliminados correctamente",
        "ventas":   cant_ventas,
        "items":    cant_items,
        "pagos":    cant_pagos,
        "turnos":   cant_turnos,
        "sesiones": cant_ses,
    }
