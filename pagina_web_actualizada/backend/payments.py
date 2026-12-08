from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
import secrets
from vault_client import obtener_secreto
from datetime import datetime, timezone
from typing import List
from pydantic import BaseModel
from fastapi import (
    FastAPI,
    Request,
    Header,
    HTTPException)
from typing import Literal
from bson import ObjectId
from database import get_colection, get_db
from zoneinfo import ZoneInfo

# fastapi


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Cargar el secreto desde Vault al iniciar Clients
    app.state.internal_secret = obtener_secreto("INTERNAL_SECRET")

    print("Secreto interno cargado correctamente desde Vault.")

    yield


app = FastAPI(
    title="API de pagos",
    lifespan=lifespan
)


@app.middleware("http")
async def verificar_gateway(request: Request, call_next):

    # Permitir documentación durante el desarrollo
    rutas_publicas = ["/docs", "/redoc", "/openapi.json"]

    if request.url.path in rutas_publicas:
        return await call_next(request)

    secreto_recibido = request.headers.get("X-Internal-Secret")
    secreto_correcto = request.app.state.internal_secret

    if (
        not secreto_recibido
        or not secrets.compare_digest(
            secreto_recibido,
            secreto_correcto
        )
    ):
        return JSONResponse(
            status_code=403,
            content={"detail": "Acceso no autorizado"}
        )

    return await call_next(request)


async def obtener_usuario(user_id: str, devolver_usuario: bool = False):
    # esta funcion sirve para validar que el userid es un objectid y existe en la base de datos,
    # la validacion de permisos la hace el gateway
    # tambien devuelve los datos del usuario si es requerido por el endpoint
    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="ID de usuario inválido"
        )

    
class Payment(BaseModel):
    metodo_pago: Literal["transferencia", "tarjeta", "efectivo"]

class PaymentUpdate(BaseModel):
    estado_entrega: Literal[
        "pendiente",
        "entregado"
    ]



@app.post("/payments/{pedido_id}", status_code=201)
async def post_payment(
    pedido_id: str,
    payment: Payment,
    user_id: str = Header(alias="X-User-ID")
):
    usuario = await obtener_usuario(user_id, devolver_usuario=True)

    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(
            status_code=400,
            detail="ID de pedido inválido"
        )

    db = get_db()

    coleccion_pedidos = get_colection(db, "orders")
    coleccion_payments = get_colection(db, "payments")

    order_id = ObjectId(pedido_id)

    pedido = await coleccion_pedidos.find_one({
        "_id": order_id
    })

    if pedido is None:
        raise HTTPException(
            status_code=404,
            detail="Pedido no encontrado"
        )

    if str(pedido["cliente_id"]) != user_id:
        raise HTTPException(
            status_code=403,
            detail="El pedido no pertenece al cliente"
        )

    # Verificar que el pedido no haya sido pagado anteriormente
    pago_existente = await coleccion_payments.find_one({
        "order_id": order_id
    })

    if pago_existente:
        raise HTTPException(
            status_code=409,
            detail="Este pedido ya tiene un pago registrado"
        )

    fecha_actual = datetime.now(ZoneInfo("America/Santiago"))

    # Calcular subtotal e IVA (el total ya incluye IVA)
    total = round(float(pedido["total"]))
    subtotal = round(total / 1.19)
    iva = total - subtotal

    # Generar número de boleta
    numero_boleta = (
        f"BOL-{fecha_actual.strftime('%Y%m%d')}-{ObjectId()}"
    )

    # Datos completos de la boleta
    boleta = {
        "numero_boleta": numero_boleta,
        "fecha_emision": fecha_actual,
        "productos": pedido["productos"],
        "direccion": pedido["direccion"],
        "subtotal": subtotal,
        "iva": iva,
        "total": total,
        "metodo_pago": payment.metodo_pago
    }

    # Registrar pago y boleta
    nuevo_payment = {
        "order_id": order_id,
        "cliente_id": ObjectId(user_id),

        # Datos de la boleta
        **boleta,

        # Datos adicionales del pedido
        "observacion": pedido.get("observacion", ""),

        # Datos de entrega
        "estado_entrega": "pendiente"
    }

    resultado = await coleccion_payments.insert_one(nuevo_payment)

    return {
        "mensaje": "Pago realizado correctamente",
        "payment_id": str(resultado.inserted_id),
        "boleta": {
            **boleta
        }
    }


@app.get("/payments/{order_id}")
async def get_payment_by_order(
    order_id: str,
    user_id: str = Header(alias="X-User-ID")
):
    if not ObjectId.is_valid(order_id):
        raise HTTPException(
            status_code=400,
            detail="ID de pedido inválido"
        )

    db = get_db()
    coleccion = get_colection(db, "payments")

    payment = await coleccion.find_one({
        "order_id": ObjectId(order_id),
        "cliente_id": ObjectId(user_id)
    })

    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró una boleta asociada a este pedido"
        )

    payment["_id"] = str(payment["_id"])
    payment["order_id"] = str(payment["order_id"])
    payment["cliente_id"] = str(payment["cliente_id"])

    return payment


@app.get("/payments")
async def get_payments(
    user_id: str = Header(alias="X-User-ID")
):
    usuario = await obtener_usuario(user_id, devolver_usuario=True)

    if usuario["rol"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para realizar esta acción"
        )

    db = get_db()
    coleccion = get_colection(db, "payments")

    payments = await coleccion.find().sort(
        "fecha_pago", -1
    ).to_list(length=100)

    for payment in payments:
        payment["_id"] = str(payment["_id"])
        payment["order_id"] = str(payment["order_id"])
        payment["cliente_id"] = str(payment["cliente_id"])

    return payments



@app.patch("/payments/{payment_id}")
async def update_payment(
    payment_id: str,
    payment: PaymentUpdate
):


    if not ObjectId.is_valid(payment_id):
        raise HTTPException(
            status_code=400,
            detail="ID de pago inválido"
        )

    db = get_db()
    coleccion = get_colection(db, "payments")

    resultado = await coleccion.update_one(
        {"_id": ObjectId(payment_id)},
        {
            "$set": {
                "estado_entrega": payment.estado_entrega
            }
        }
    )

    if resultado.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Pago no encontrado"
        )

    return {
        "mensaje": "Estado de entrega actualizado correctamente",
        "payment_id": payment_id,
        "estado_entrega": payment.estado_entrega
    }
