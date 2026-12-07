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
    order_id: str
    metodo_pago: Literal["transferencia", "tarjeta", "efectivo"]

class PaymentUpdate(BaseModel):
    estado_entrega: Literal[
        "pendiente",
        "en_preparacion",
        "en_camino",
        "entregado"
    ]

@app.post("/payments", status_code=201)
async def post_payment(
    payment: Payment,
    user_id: str = Header(alias="X-User-ID")
):
    usuario = await obtener_usuario(user_id, devolver_usuario=True)

    if not ObjectId.is_valid(payment.order_id):
        raise HTTPException(
            status_code=400,
            detail="ID de pedido inválido"
        )

    db = get_db()

    coleccion_pedidos = get_colection(db, "orders")
    coleccion_payments = get_colection(db, "payments")

    order_id = ObjectId(payment.order_id)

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

    fecha_actual = datetime.now(timezone.utc)

    nuevo_payment = {
        "numero_boleta": f"BOL-{fecha_actual.strftime('%Y%m%d')}-{ObjectId()}",
        "order_id": order_id,
        "cliente_id": ObjectId(user_id),

        # Datos del pedido
        "productos": pedido["productos"],
        "direccion": pedido["direccion"],
        "total": pedido["total"],
        "observacion": pedido.get("observacion", ""),

        # Datos del pago
        "metodo_pago": payment.metodo_pago,
        "fecha_pago": fecha_actual,

        # Datos de entrega
        "estado_entrega": "pendiente"
    }

    resultado = await coleccion_payments.insert_one(nuevo_payment)

    return {
        "mensaje": "Pago realizado correctamente",
        "payment_id": str(resultado.inserted_id),
        "boleta": {
            "numero_boleta": nuevo_payment["numero_boleta"],
            "fecha_emision": fecha_actual,
            "productos": nuevo_payment["productos"],
            "direccion": nuevo_payment["direccion"],
            "subtotal": round(pedido["total"] / 1.19),
            "iva": pedido["total"] - round(pedido["total"] / 1.19),
            "total": pedido["total"],
            "metodo_pago": payment.metodo_pago
        }
    }



@app.get("/payments/me")
async def get_my_payments(
    user_id: str = Header(alias="X-User-ID")
):
    db = get_db()
    coleccion = get_colection(db, "payments")

    payments = await coleccion.find({
        "cliente_id": ObjectId(user_id)
    }).sort("fecha_pago", -1).to_list(length=100)

    for payment in payments:
        payment["_id"] = str(payment["_id"])
        payment["order_id"] = str(payment["order_id"])
        payment["cliente_id"] = str(payment["cliente_id"])

    return payments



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
    payment: PaymentUpdate,
    user_id: str = Header(alias="X-User-ID")
):
    usuario = await obtener_usuario(user_id, devolver_usuario=True)

    if usuario["rol"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para realizar esta acción"
        )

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