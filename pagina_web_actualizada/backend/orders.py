from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
import secrets
from vault_client import obtener_secreto
from datetime import datetime, timezone, date
from typing import List
from pydantic import BaseModel, Field, EmailStr
from fastapi import (
    FastAPI,
    Request,
    Header,
    HTTPException)
from typing import Literal
from pymongo.errors import DuplicateKeyError
from pwdlib import PasswordHash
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
    title="API de ordenes",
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
    # esta funcion sirve para validar que el userid es un objectid y existe en la base de datos, la validacion de permisos la hace el gateway
    # tambien devuelve los datos del usuario si es requerido por el endpoint
    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="ID de usuario inválido"
        )

    db = get_db()
    coleccion_usuarios = get_colection(db, "users")
    usuario = await coleccion_usuarios.find_one({
        "_id": ObjectId(user_id)
    })

    if usuario is None:
        raise HTTPException(
            status_code=404,
            detail="Usuario no encontrado"
        )

    return usuario
class ProductoPedido(BaseModel):
    producto_id: str
    cantidad: int = Field(gt=0)


class Order(BaseModel):
    productos: List[ProductoPedido] = Field(min_length=1)
    observacion: str = ""
    direccion: str | None = None

async def calcular_total(productos_pedido, coleccion_productos):
    total = 0

    for item in productos_pedido:
        if not ObjectId.is_valid(item.producto_id):
            raise HTTPException(
                status_code=400,
                detail=f"ID de producto inválido: {item.producto_id}"
            )

        producto = await coleccion_productos.find_one({
            "_id": ObjectId(item.producto_id)
        })

        if producto is None:
            raise HTTPException(
                status_code=404,
                detail=f"Producto {item.producto_id} no encontrado"
            )

        if not producto.get("disponible", True):
            raise HTTPException(
                status_code=400,
                detail=f"Producto no disponible: {producto.get('nombre', item.producto_id)}"
            )

        cantidad = item.cantidad
        total += producto["precio"] * cantidad

    return total

@app.post("/orders", status_code=201)
async def post_order(order: Order, user_id: str = Header(alias="X-User-ID")):

    usuario = await obtener_usuario(user_id, devolver_usuario=True)

    db = get_db()

    coleccion_pedidos = get_colection(db, "orders")
    coleccion_productos = get_colection(db, "products")

    total = await calcular_total(
        order.productos,
        coleccion_productos
    )

    nuevo_order = order.model_dump()

    nuevo_order["cliente_id"] = ObjectId(user_id)

    nuevo_order["productos"] = []

    for item in order.productos:
        producto = await coleccion_productos.find_one({
            "_id": ObjectId(item.producto_id)
        })

        nuevo_order["productos"].append({
            "producto_id": item.producto_id,
            "nombre": producto["nombre"],
            "precio": producto["precio"],
            "cantidad": item.cantidad
        })

    nuevo_order["direccion"] = usuario["direccion"]
    nuevo_order["total"] = total
    nuevo_order["estado"] = "pendiente"
    nuevo_order["fecha"] = datetime.now(timezone.utc)

    resultado = await coleccion_pedidos.insert_one(nuevo_order)

    return {
        "mensaje": "Pedido creado correctamente",
        "id": str(resultado.inserted_id),
        "total": total,
        "estado": nuevo_order["estado"]
    }


@app.get("/orders/me")
async def get_my_orders(
    user_id: str = Header(alias="X-User-ID")
):
    await obtener_usuario(user_id)

    # Conectar con MongoDB
    db = get_db()
    coleccion = get_colection(db, "orders")

    # Buscar todos los pedidos del usuario
    orders = await coleccion.find(
        {"cliente_id": ObjectId(user_id)}
    ).to_list(length=100)

    # Convertir los ObjectId a string
    for order in orders:
        order["_id"] = str(order["_id"])
        order["cliente_id"] = str(order["cliente_id"])

    return orders


class OrderUpdate(BaseModel):
    estado: Literal["entregado", "devuelto"]


@app.patch("/admin/orders/{pedido_id}")
async def update_order(
    pedido_id: str,
    cambios: OrderUpdate,
    user_id: str = Header(alias="X-User-ID")
):
    # Validar ID
    if not ObjectId.is_valid(pedido_id):
        raise HTTPException(
            status_code=400,
            detail="ID de pedido inválido"
        )

    # Obtener información del usuario
    usuario = await obtener_usuario(user_id, devolver_usuario=True)
    rol = usuario["rol"]

    if rol not in ["admin", "despachador"]:
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para modificar pedidos"
        )

    db = get_db()
    coleccion = get_colection(db, "orders")

    pedido_oid = ObjectId(pedido_id)

    pedido = await coleccion.find_one({
        "_id": pedido_oid
    })

    if pedido is None:
        raise HTTPException(
            status_code=404,
            detail="Pedido no encontrado"
        )

    estado_actual = pedido["estado"]
    estado_nuevo = cambios.estado

    # Validar transiciones según el rol
    if rol == "admin":
        transiciones = {
            "pendiente": ["pagado"],
            "pagado": ["devuelto"]
        }

    elif rol == "despachador":
        transiciones = {
            "pagado": ["entregado"]
        }

    estados_permitidos = transiciones.get(estado_actual, [])

    if estado_nuevo not in estados_permitidos:
        raise HTTPException(
            status_code=400,
            detail=f"No puedes cambiar el pedido de '{estado_actual}' a '{estado_nuevo}'"
        )

    # Actualizar comprobando nuevamente el estado actual
    resultado = await coleccion.update_one(
        {
            "_id": pedido_oid,
            "estado": estado_actual
        },
        {
            "$set": {
                "estado": estado_nuevo
            }
        }
    )

    if resultado.modified_count == 0:
        raise HTTPException(
            status_code=409,
            detail="El pedido ya fue actualizado"
        )

    return {
        "mensaje": "Estado del pedido actualizado correctamente",
        "pedido_id": pedido_id,
        "estado_anterior": estado_actual,
        "estado": estado_nuevo
    }


@app.get('/admin/orders')
async def get_orders(
    user_id: str = Header(alias="X-User-ID")
):
    db = get_db()
    collection = get_colection(db, 'orders')

    orders = await collection.find().sort(
        "fecha", -1
    ).limit(50).to_list(length=50)

    for order in orders:
        order['_id'] = str(order['_id'])
        order['cliente_id'] = str(order['cliente_id'])

    return orders


@app.get("/despacho")
async def get_despachos(
    user_id: str = Header(alias="X-User-ID")
):
    db = get_db()
    coleccion = get_colection(db, "payments")

    boletas = await coleccion.find({
        "estado_entrega": "pendiente"
    }).to_list(length=100)

    for boleta in boletas:
        boleta["_id"] = str(boleta["_id"])
        boleta["order_id"] = str(boleta["order_id"])
        boleta["cliente_id"] = str(boleta["cliente_id"])

    return boletas