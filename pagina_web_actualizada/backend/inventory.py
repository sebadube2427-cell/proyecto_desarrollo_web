from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
import secrets
from vault_client import obtener_secreto
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl
from fastapi import (
    FastAPI,
    Request,
    Header,
    HTTPException)
from typing import Literal
from pymongo.errors import DuplicateKeyError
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
    title="API de inventario",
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


@app.get("/health")
async def health_check():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}



@app.get("/products")
async def get_products():
    db = get_db()
    coleccion = get_colection(db, "products")

    productos = await coleccion.find({"disponible": True}).to_list(length=100)

    for producto in productos:
        producto["_id"] = str(producto["_id"])

    return productos


class ProductUpdate(BaseModel):
    precio: float | None = Field(default=None, gt=0)
    disponible: bool | None = None


@app.patch("/admin/products/{producto_id}")
async def update_product(
    producto_id: str,
    cambios: ProductUpdate
):
    if not ObjectId.is_valid(producto_id):
        raise HTTPException(
            status_code=400,
            detail="ID de producto inválido"
        )

    db = get_db()
    coleccion = get_colection(db, "products")

    cambios_producto = cambios.model_dump(exclude_unset=True)

    if not cambios_producto:
        raise HTTPException(
            status_code=400,
            detail="No se enviaron campos para actualizar"
        )

    resultado = await coleccion.update_one(
        {"_id": ObjectId(producto_id)},
        {"$set": cambios_producto}
    )

    if resultado.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Producto no encontrado"
        )

    return {
        "mensaje": "Producto actualizado correctamente",
        "campos_actualizados": list(cambios_producto.keys())
    }


class ProductCreate(BaseModel):
    nombre: str = Field(min_length=1)
    precio: float = Field(gt=0)
    categoria: Literal["entrada", "fondo", "postre", "bebida"]
    imagen: HttpUrl
    disponible: bool = True
    masvendidos: bool = False


@app.post("/admin/products", status_code=201)
async def crear_producto(producto: ProductCreate):

    db = get_db()
    coleccion = get_colection(db, "products")

    nuevo_producto = producto.model_dump(mode="json")

    resultado = await coleccion.insert_one(nuevo_producto)

    return {
        "mensaje": "Producto creado correctamente",
        "producto_id": str(resultado.inserted_id)
    }