
import strawberry
import httpx

from graphql import GraphQLError
from strawberry.types import Info
from strawberry.scalars import JSON


# URLs de los microservicios
ORDERS_API = "http://127.0.0.1:9300"
PAYMENTS_API = "http://127.0.0.1:9400"


async def consultar_servicio(
    url: str,
    info: Info,
    admin_requerido: bool = False
):
    contexto = info.context

    user_id = contexto.get("user_id")
    rol = contexto.get("rol")
    internal_secret = contexto.get("internal_secret")

    # Verificar autenticación
    if not user_id or not rol:
        raise GraphQLError("Debes iniciar sesión para realizar esta consulta")

    # Verificar rol permitido
    if rol not in ("cliente", "user", "admin"):
        raise GraphQLError("No tienes permisos para realizar esta consulta")

    # Verificar permisos de administrador
    if admin_requerido and rol != "admin":
        raise GraphQLError("No tienes permisos de administrador")

    headers = {
        "X-Internal-Secret": internal_secret,
        "X-User-ID": user_id,
        "X-User-Rol": rol
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers)

        if response.status_code == 401:
            raise GraphQLError("No autorizado")

        if response.status_code == 403:
            raise GraphQLError("No tienes permisos para realizar esta consulta")

        if response.status_code >= 400:
            raise GraphQLError("Error al consultar el microservicio")

        return response.json()

    except httpx.RequestError:
        raise GraphQLError("No fue posible conectar con el microservicio")


@strawberry.type
class Query:

    # Pedidos del usuario autenticado
    @strawberry.field
    async def my_orders(self, info: Info) -> list[JSON]:

        return await consultar_servicio(
            f"{ORDERS_API}/orders/me",
            info
        )

    # Todos los pedidos (solo administrador)
    @strawberry.field
    async def orders(self, info: Info) -> list[JSON]:

        return await consultar_servicio(
            f"{ORDERS_API}/admin/orders",
            info,
            admin_requerido=True
        )

    # Todas las boletas (solo administrador)
    @strawberry.field
    async def payments(self, info: Info) -> list[JSON]:

        return await consultar_servicio(
            f"{PAYMENTS_API}/payments",
            info,
            admin_requerido=True
        )


schema = strawberry.Schema(query=Query)
