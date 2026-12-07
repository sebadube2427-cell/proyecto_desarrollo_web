from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Request
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from database import get_colection, get_db
from typing import Literal
import secrets

from vault_client import obtener_secreto


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Cargar el secreto desde Vault al iniciar Admin
    app.state.internal_secret = obtener_secreto("INTERNAL_SECRET")

    print("Secreto interno cargado correctamente desde Vault.")

    yield


app = FastAPI(
    title="Admin API",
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


def convertir_objectid(documento):
    if isinstance(documento, ObjectId):
        return str(documento)

    if isinstance(documento, dict):
        return {
            clave: convertir_objectid(valor)
            for clave, valor in documento.items()
        }

    if isinstance(documento, list):
        return [convertir_objectid(elemento) for elemento in documento]

    return documento



@app.get('/admin/solicitudes')
async def get_solicitudes(
    user_id: str = Header(alias="X-User-ID")
):
    db = get_db()
    collection = get_colection(db, 'solicitudes')

    solicitudes = await collection.find(
        {"estado": "pendiente"}
    ).sort(
        "fecha_creacion", -1
    ).limit(25).to_list(length=25)

    return convertir_objectid(solicitudes)


@app.get('/admin/ganancias')
async def get_ganancias(
    user_id: str = Header(alias="X-User-ID")
):
    db = get_db()
    collection = get_colection(db, 'orders')

    fecha_inicio = datetime.now(timezone.utc) - timedelta(days=30)

    cursor = await collection.aggregate([
        {
            "$match": {
                "estado": "pagado",
                "fecha": {"$gte": fecha_inicio}
            }
        },
        {
            "$group": {
                "_id": None,
                "ganancias": {"$sum": "$total"},
                "cantidad_pedidos": {"$sum": 1}
            }
        }
    ])

    resultado = await cursor.to_list(length=1)

    if not resultado:
        return {
            "ganancias": 0,
            "cantidad_pedidos": 0,
            "periodo_dias": 30
        }

    return {
        "ganancias": resultado[0]["ganancias"],
        "cantidad_pedidos": resultado[0]["cantidad_pedidos"],
        "periodo_dias": 30
    }


