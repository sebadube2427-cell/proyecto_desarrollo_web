# Sabor Limeño

Página web tipo ecommerce desarrollada en el contexto de la asignatura **Desarrollo Web y Móvil UNAB 2026**.

El proyecto corresponde al **caso 7**, que consiste en desarrollar una plataforma de comercio electrónico para un restaurante peruano ficticio llamado **Sabor Limeño**. La aplicación cuenta con una interfaz responsiva que permite a los clientes crear una cuenta, iniciar sesión, revisar el menú, realizar pedidos a domicilio, consultar sus compras y enviar solicitudes al restaurante. Además, dispone de un panel administrativo para gestionar productos, pedidos, pagos y solicitudes de los clientes.

# Arquitectura y Diseño del Backend

**Estudiante:** Sebastián Dubé
**Profesor:** Ernesto Vivanco
**NRC:** 8480

## Introducción

El backend del sistema fue desarrollado utilizando una arquitectura basada en microservicios, con el objetivo de separar las responsabilidades y facilitar el mantenimiento de los distintos componentes de la aplicación. Para ello, se implementó un API Gateway como punto de entrada principal, encargado de recibir las solicitudes del frontend, gestionar la autenticación y autorización de los usuarios y derivar cada petición al servicio correspondiente.

El sistema cuenta con servicios independientes para autenticación, gestión de clientes, administración, inventario, pedidos y pagos. Estos servicios fueron desarrollados utilizando Python y FastAPI, mientras que MongoDB se utiliza como sistema de persistencia de datos. Adicionalmente, se incorporó HashiCorp Vault para la administración centralizada de secretos y credenciales.

Como complemento a la API REST, se implementó una API GraphQL básica que permite consultar información de pedidos mediante un único endpoint, reutilizando la lógica y los endpoints existentes de los microservicios.

Junto con el backend se entrega el frontend de la aplicación, que permite interactuar con las principales funcionalidades del sistema, como el registro e inicio de sesión, consulta del menú, creación de pedidos, gestión de solicitudes y operaciones administrativas.

## Gateway.py

En este archivo se implementa el API Gateway, que funciona como punto de entrada principal para las solicitudes dirigidas al backend. Su responsabilidad es recibir las peticiones del frontend, identificar el servicio al que corresponden y gestionar las condiciones de acceso antes de reenviarlas.

La variable `routes` contiene la configuración de las rutas disponibles, incluyendo el método HTTP, el servicio de destino, los permisos requeridos y si es necesario contar con una sesión activa. Esta configuración es utilizada por la función `buscar_ruta`, que identifica la ruta correspondiente a cada solicitud, incluyendo aquellas que contienen parámetros dinámicos.

La función `gateway` procesa las solicitudes recibidas, consulta la configuración de rutas y verifica si el usuario cuenta con una sesión válida. Para ello, se comunica con el servicio de autenticación mediante el endpoint `introspect`. También comprueba los permisos asociados al rol del usuario antes de permitir el acceso a los recursos protegidos.

Una vez validada la solicitud, el Gateway incorpora la información necesaria para la comunicación interna, como el identificador del usuario, su rol y el secreto compartido entre servicios. Posteriormente, reenvía la petición al microservicio correspondiente y devuelve su respuesta al frontend.

Además de actuar como intermediario para las solicitudes REST, el Gateway integra el endpoint de GraphQL, centralizando también el acceso a las consultas de esta API.

De esta manera, el frontend no necesita comunicarse directamente con cada microservicio, manteniendo un único punto de entrada y centralizando parte importante de la lógica de seguridad.

## Auth_service.py

El servicio de autenticación es responsable de gestionar el inicio y cierre de sesión de los usuarios, así como de validar la vigencia de las sesiones existentes.

Dispone de tres endpoints principales:

- `login`: verifica las credenciales del usuario y genera un token de sesión.
- `introspect`: permite comprobar si una sesión continúa activa y obtener información asociada al usuario, como su identificador y rol.
- `logout`: invalida la sesión y elimina la cookie correspondiente.

Los tokens de sesión se entregan mediante cookies con la propiedad `HttpOnly`, evitando que puedan ser accedidos directamente desde JavaScript. Además, las sesiones cuentan con un tiempo de expiración definido.

Finalmente, el servicio incorpora un middleware de seguridad que valida el secreto interno obtenido desde HashiCorp Vault. Esto permite restringir el acceso a sus endpoints a las solicitudes que provienen de componentes autorizados del backend.

## Clients.py

El servicio Clients contiene los endpoints destinados a las operaciones que pueden realizar los usuarios del sistema desde su cuenta.

Entre sus funcionalidades se encuentran el registro de nuevas cuentas, la consulta y modificación de datos personales y el envío de solicitudes al restaurante, como solicitudes de contacto o anulación de pedidos.

Para garantizar la integridad de la información, se utilizan modelos de validación de Pydantic (`BaseModel`), que definen los campos y tipos de datos que pueden recibirse en cada solicitud. Esto permite restringir la información que los usuarios pueden enviar o modificar, evitando, por ejemplo, que puedan asignarse roles administrativos o alterar directamente los precios de los productos.

Los datos que deben ser determinados por el sistema, como identificadores, roles, estados y totales de los pedidos, son generados o calculados directamente en el backend.

Al igual que los demás microservicios, incorpora un middleware que valida el secreto interno obtenido desde HashiCorp Vault, rechazando las solicitudes que no incluyan las credenciales de comunicación correspondientes.

## Admin.py

El servicio Admin contiene los endpoints destinados a las operaciones administrativas del sistema, separando estas funcionalidades de aquellas disponibles para los clientes.

Entre sus principales funcionalidades se encuentra la consulta de ventas y ganancias en determinados períodos y la revisión de solicitudes realizadas por los clientes.

Para validar la información recibida, se utilizan modelos Pydantic (`BaseModel`), que permiten definir los campos y valores aceptados para cada operación. Esto ayuda a evitar modificaciones indebidas sobre los datos del sistema.

Este microservicio no realiza directamente la autenticación de los usuarios. Esa responsabilidad recae en el API Gateway, que verifica la existencia de una sesión activa y comprueba que el usuario tenga los permisos administrativos necesarios antes de permitir el acceso a sus endpoints.

Además, incorpora un middleware que valida el secreto interno obtenido desde HashiCorp Vault, asegurando que las solicitudes provengan de un componente autorizado del backend.

## Inventory.py

El servicio Inventory se encarga de gestionar las operaciones relacionadas con el inventario de productos del restaurante.

Entre sus funcionalidades se encuentra la consulta de los productos disponibles para los clientes, así como las operaciones administrativas relacionadas con su disponibilidad. Esto permite mantener separado el manejo del catálogo de productos de otras responsabilidades del sistema, como la gestión de pedidos o pagos.

Al igual que los demás microservicios, utiliza MongoDB para acceder a la información persistente y modelos de Pydantic para validar los datos recibidos. También incorpora un middleware de seguridad que verifica el secreto interno obtenido desde HashiCorp Vault.

## Orders.py

El servicio Orders se encarga de gestionar las operaciones relacionadas con los pedidos realizados por los clientes.

Entre sus principales funcionalidades se encuentran la creación de pedidos, la consulta del historial de compras de un usuario y la consulta administrativa de los pedidos registrados en el sistema. También permite gestionar los cambios de estado de los pedidos y consultar aquellos que requieren seguimiento para su despacho.

Al momento de crear un pedido, el backend procesa la información recibida y determina los datos correspondientes al pedido, evitando depender de valores enviados directamente por el frontend para información sensible, como los totales o los estados.

El servicio utiliza MongoDB para almacenar y consultar los pedidos, además de modelos Pydantic para validar las solicitudes. Su acceso se encuentra protegido mediante el secreto interno compartido entre los servicios del backend.

## Payments.py

El servicio Payments se encarga de gestionar la información relacionada con los pagos de los pedidos.

Entre sus funcionalidades se encuentran la creación de registros de pago, la consulta de pagos asociados a un pedido y la consulta administrativa de los pagos registrados. También permite gestionar la información necesaria para representar el comprobante de pago asociado a una compra.

Los pagos de este proyecto tienen carácter simulado, por lo que no se realiza una integración con entidades bancarias ni con plataformas externas de procesamiento de pagos. Su propósito es representar el flujo de pago dentro de la aplicación y mantener un registro de las transacciones realizadas.

La información se almacena en MongoDB y se valida mediante modelos Pydantic. Al igual que los demás microservicios, el acceso a sus endpoints se encuentra protegido mediante el secreto interno obtenido desde HashiCorp Vault.

## Graphql_schema.py

Este módulo contiene la definición del esquema GraphQL del sistema, implementado utilizando la biblioteca Strawberry.

Su objetivo es ofrecer una alternativa a las consultas REST tradicionales, permitiendo solicitar información mediante un único endpoint y seleccionar los datos que se necesitan.

Actualmente, dispone de consultas para obtener los pedidos del usuario autenticado (`myOrders`), consultar todos los pedidos registrados (`orders`) y obtener los pagos del sistema (`payments`).

Los resolvers de GraphQL no acceden directamente a MongoDB, sino que realizan solicitudes HTTP a los endpoints REST de los microservicios Orders y Payments. De esta manera, se reutiliza la lógica de negocio y las validaciones existentes, evitando duplicar operaciones o implementar una segunda capa de acceso a los datos.

La autenticación se realiza utilizando la sesión del usuario, recibida mediante la cookie correspondiente y validada a través del servicio Auth. Además, las consultas administrativas comprueban que el usuario tenga el rol requerido.

## Vault_client.py

Este módulo se encarga de establecer la comunicación entre los servicios del backend y HashiCorp Vault, utilizado como administrador centralizado de secretos.

Para ello, implementa la función `obtener_secreto`, que permite recuperar credenciales y claves almacenadas de forma segura, evitando tener que escribir información sensible directamente en el código fuente.

La función crea un cliente de Vault utilizando las variables de entorno `VAULT_ADDR` y `VAULT_TOKEN`, verifica que la autenticación sea válida y posteriormente consulta el secreto solicitado dentro del motor de almacenamiento KV versión 2.

Finalmente, devuelve el valor correspondiente al nombre indicado, permitiendo que los distintos microservicios obtengan los secretos que necesitan durante su inicialización.

## Database.py

Este módulo se encarga de establecer y administrar la conexión con la base de datos MongoDB, utilizando el controlador asíncrono `AsyncMongoClient` de PyMongo.

En él se define la dirección de conexión, el nombre de la base de datos y las funciones auxiliares `get_db()` y `get_colection()`, que permiten obtener la instancia de la base de datos y acceder a sus respectivas colecciones desde los distintos microservicios.

Este archivo no implementa mecanismos propios de autenticación o autorización, ya que no constituye un servicio ni un punto de entrada accesible para los usuarios, sino un módulo interno de infraestructura utilizado exclusivamente por el backend.

El control de acceso se realiza en las capas superiores, mediante el Gateway y los microservicios, que validan las solicitudes y determinan qué operaciones pueden ejecutarse sobre los datos. Además, MongoDB se mantiene como un servicio independiente dentro del entorno de desarrollo, sin exponer sus operaciones directamente al frontend.

Por lo tanto, la responsabilidad de este módulo es gestionar la conexión y facilitar el acceso a los datos, mientras que los controles de seguridad se aplican en los componentes que interactúan con las solicitudes de los usuarios.

## Diagrama de componentes:

<img width="2144" height="2658" alt="mermaid-diagram" src="https://github.com/user-attachments/assets/90b4f6e2-021e-492d-9f7a-6e002c77f6b1" />
Este diagrama representa la estructura lógica del sistema y la relación entre sus principales componentes. Se muestran el frontend, el API Gateway, los microservicios y los servicios externos de infraestructura, como MongoDB y HashiCorp Vault. También se representa la comunicación entre los servicios mediante solicitudes HTTP y la integración de GraphQL.


## Diagrama de despliegue:
<img width="1840" height="1424" alt="mermaid-diagram(1)" src="https://github.com/user-attachments/assets/261ac87f-6fdf-414f-8747-38f6f2325d94" />
Este diagrama muestra cómo se distribuyen los distintos componentes del sistema dentro del entorno de ejecución. Se identifican los puertos utilizados por el frontend, el Gateway y cada microservicio, además de los servicios de MongoDB y HashiCorp Vault. También permite visualizar cómo se comunican entre sí los distintos componentes.


## Diagrama de casos de uso: 
<img width="1160" height="1464" alt="mermaid-diagram(2)" src="https://github.com/user-attachments/assets/a2c6d493-e384-4c09-9205-4761162284bc" />
Este diagrama representa las principales funcionalidades que ofrece la aplicación y cómo interactúan con ella los distintos actores. Se consideran los roles de cliente, administrador y despachador, mostrando las operaciones disponibles para cada uno, desde la realización de pedidos hasta la gestión administrativa y el seguimiento de despachos.

# 4. Instalación, configuración y ejecución del backend

## 4.1. Requisitos previos

Para ejecutar el backend es necesario contar con las siguientes
herramientas instaladas:

-   **Python:** lenguaje utilizado para desarrollar los servicios del
    backend.
-   **MongoDB Community Server:** sistema gestor de bases de datos
    utilizado para almacenar la información del sistema.
-   **HashiCorp Vault:** administrador de secretos utilizado para
    almacenar y proporcionar las claves internas de comunicación entre
    servicios.
-   **HashiCorp Vault CLI:** herramienta de línea de comandos para
    configurar Vault y administrar sus secretos.
-   **curl:** herramienta para realizar solicitudes HTTP y probar los
    endpoints del backend desde una terminal.

## 4.2. Instalación de dependencias

Una vez descargado el proyecto, se debe abrir una terminal en la carpeta
donde se encuentran los archivos Python del backend.

Se recomienda crear un entorno virtual para mantener aisladas las
dependencias:

``` powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Posteriormente, instalar las siguientes librerías:

``` powershell
pip install fastapi uvicorn httpx pymongo hvac pwdlib email-validator
```
``` powershell
pip install fastapi uvicorn httpx pymongo hvac pwdlib email-validator "strawberry-graphql[fastapi]"
```

Estas librerías cumplen las siguientes funciones:

  -----------------------------------------------------------------------
  Librería                            Utilización
  ----------------------------------- -----------------------------------
  FastAPI                             Construcción de los servicios y sus
                                      endpoints.

  Uvicorn                             Servidor ASGI encargado de ejecutar
                                      las aplicaciones FastAPI.

  HTTPX                               Comunicación HTTP entre el Gateway
                                      y los microservicios.

  PyMongo                             Conexión y operaciones con MongoDB.

  HVAC                                Comunicación con HashiCorp Vault.

  pwdlib                              Hash y verificación de contraseñas.

  email-validator                     Validación de direcciones de correo
                                      electrónico mediante Pydantic.

  -----------------------------------------------------------------------

## 4.3. Configuración de variables de entorno

Antes de ejecutar los servicios es necesario configurar las variables de
entorno utilizadas para establecer la conexión con MongoDB y HashiCorp
Vault.

Las variables requeridas son:

  -----------------------------------------------------------------------
  Variable                            Descripción
  ----------------------------------- -----------------------------------
  `MONGO_URL`                         Dirección de conexión a MongoDB.

  `NOMBRE_DB`                         Nombre de la base de datos que
                                      utilizará el sistema.

  `VAULT_ADDR`                        Dirección donde se encuentra
                                      ejecutándose HashiCorp Vault.

  `VAULT_TOKEN`                       Token de acceso limitado utilizado
                                      por los servicios para consultar
                                      los secretos almacenados en Vault.
  -----------------------------------------------------------------------

En PowerShell, las variables se pueden configurar mediante los
siguientes comandos:

``` powershell
$env:MONGO_URL="mongodb://localhost:27017"
$env:NOMBRE_DB="production"
$env:VAULT_ADDR="http://127.0.0.1:8200"
$env:VAULT_TOKEN="TOKEN_LIMITADO"
```

Estas variables deben configurarse en cada terminal desde la cual se
ejecutará un servicio que las necesite. En particular, MongoDB es
utilizado por Clients y Admin, mientras que Vault es utilizado por los
cuatro servicios del backend.

### Configuración inicial de HashiCorp Vault

Para preparar Vault, primero se debe iniciar el servidor en modo
desarrollo:

``` powershell
cd C:\Hashicorp\Vault
.\vault server -dev
```

La terminal debe permanecer abierta mientras se ejecuta el backend. Al
iniciar, Vault entrega un token raíz (*root token*), que se utilizará
únicamente para realizar la configuración inicial.

En otra terminal, configurar la dirección y el token raíz:

``` powershell
$env:VAULT_ADDR="http://127.0.0.1:8200"
$env:VAULT_TOKEN="TOKEN_ROOT"
```

A continuación, generar el secreto interno que utilizarán los
microservicios para verificar que las solicitudes provengan del Gateway:

``` powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$INTERNAL_SECRET = [Convert]::ToBase64String($bytes)
```

Almacenar el secreto en Vault:

``` powershell
.\vault kv put secret/desarrollo-web INTERNAL_SECRET="$INTERNAL_SECRET"
```

Posteriormente, crear una política que permita únicamente consultar el
secreto almacenado:

``` powershell
$policy = @'
path "secret/data/desarrollo-web" {
    capabilities = ["read"]
}
'@

$policy | .\vault policy write desarrollo-web-read -
```

Finalmente, generar un token limitado asociado a dicha política:

``` powershell
.\vault token create -policy="desarrollo-web-read" -ttl="768h"
```

El token generado debe utilizarse como valor de la variable
`VAULT_TOKEN` en los servicios del backend. El token raíz no debe
utilizarse para ejecutar las aplicaciones.

El secreto `INTERNAL_SECRET` se mantiene almacenado en Vault y es
recuperado por los servicios durante su inicialización, sin necesidad de
escribirlo directamente en los archivos Python.

**Nota:** Vault se utiliza en modo desarrollo para facilitar la
evaluación local. En este modo, los datos se mantienen en memoria y se
pierden al detener el servidor, por lo que será necesario repetir la
configuración inicial al volver a iniciarlo.

## 4.4. Ejecución de los servicios

Una vez instaladas las dependencias, iniciada la base de datos,
configuradas las variables de entorno y preparado Vault, se pueden
ejecutar los distintos servicios.

Cada servicio debe iniciarse en una terminal independiente, manteniendo
las terminales abiertas mientras se realizan las pruebas.

El orden recomendado de ejecución es el siguiente:

**1. HashiCorp Vault**

``` powershell
cd C:\Hashicorp\Vault
.\vault server -dev
```

**2. Auth Service**

Desde la carpeta del backend:

``` powershell
uvicorn auth_service:app --host 127.0.0.1 --reload --port 8100
```

**3. Clients API**

``` powershell
uvicorn clients:app --host 127.0.0.1 --reload --port 9000
```

**4. Admin API**

``` powershell
uvicorn admin:app --host 127.0.0.1 --reload --port 9100
```

**5. API Gateway**

``` powershell
uvicorn gateway:app --host 127.0.0.1 --reload --port 8000
```

**6. inventory API**

``` powershell
uvicorn inventory:app --host 127.0.0.1 --reload --port 9200
```

**7. orders API**

``` powershell
uvicorn orders:app --host 127.0.0.1 --reload --port 9300
```

**8. payments API**

``` powershell
uvicorn payments:app --host 127.0.0.1 --reload --port 9400
```

El Gateway debe iniciarse después de los demás servicios, ya que es el
punto de entrada principal y se encarga de derivar las solicitudes hacia
ellos.

Una vez iniciados correctamente, las aplicaciones quedan disponibles en
sus respectivos puertos.

## 4.5. Pruebas del backend mediante solicitudes HTTP

Para comprobar el funcionamiento del backend se pueden utilizar
solicitudes HTTP mediante `curl.exe` desde PowerShell.

La documentación interactiva de FastAPI también se encuentra disponible
en las siguientes direcciones:

  -----------------------------------------------------------------------
  Servicio                            Documentación
  ----------------------------------- -----------------------------------
  Gateway                             <http://127.0.0.1:8000/docs>

  Auth Service                        <http://127.0.0.1:8100/docs>

  Clients API                         <http://127.0.0.1:9000/docs>

  Admin API                           <http://127.0.0.1:9100/docs>
  -----------------------------------------------------------------------

Se recomienda utilizar principalmente la documentación del Gateway, ya
que representa el punto de entrada previsto para las solicitudes
externas.

### A. Comprobar el acceso público

Consultar los productos disponibles:

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/products"
```

Resultado esperado: HTTP 200 y un listado de productos almacenados en
MongoDB.

### B. Comprobar el inicio de sesión

Para iniciar sesión se debe utilizar una cuenta previamente registrada:

``` powershell
curl.exe -X POST "http://127.0.0.1:8000/api/login" -H "Content-Type: application/json" -c cliente.txt -d '{"email":"CORREO_CLIENTE","password":"CONTRASEÑA"}'
```

La opción `-c cliente.txt` permite guardar la cookie de sesión recibida
para utilizarla en las siguientes solicitudes.

### C. Consultar la sesión

``` powershell
curl.exe -X POST "http://127.0.0.1:8000/api/introspect" -b cliente.txt
```

Resultado esperado: información de la sesión activa, incluyendo el
identificador y rol del usuario.

### D. Consultar el perfil del usuario

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/users/me" -b cliente.txt
```

Resultado esperado: información del usuario autenticado.

### E. Consultar pedidos del usuario

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/orders/me" -b cliente.txt
```

Resultado esperado: listado de pedidos asociados al usuario autenticado.

### F. Comprobar el acceso administrativo

Para estas pruebas se debe iniciar sesión con una cuenta que tenga el
rol de administrador:

``` powershell
curl.exe -X POST "http://127.0.0.1:8000/api/login" -H "Content-Type: application/json" -c admin.txt -d '{"email":"CORREO_ADMIN","password":"CONTRASEÑA"}'
```

Consultar los pedidos:

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/admin/orders" -b admin.txt
```

Consultar las solicitudes pendientes:

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/admin/solicitudes" -b admin.txt
```

Consultar las ganancias:

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/admin/ganancias" -b admin.txt
```

### G. Comprobar la protección de los microservicios

Los microservicios no deben aceptar solicitudes directas que no incluyan
el secreto interno enviado por el Gateway.

Se puede comprobar intentando acceder directamente a Clients:

``` powershell
curl.exe -X GET "http://127.0.0.1:9000/products"
```

Y a Admin:

``` powershell
curl.exe -X GET "http://127.0.0.1:9100/admin/orders"
```

### H. Comprobar el control de acceso administrativo

Iniciando sesión con una cuenta de cliente, intentar consultar los
pedidos administrativos:

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/admin/orders" -b cliente.txt
```

### I. Comprobar el cierre de sesión

``` powershell
curl.exe -X POST "http://127.0.0.1:8000/api/logout" -b admin.txt -c admin.txt
```

Posteriormente, intentar consultar nuevamente un recurso privado:

``` powershell
curl.exe -X GET "http://127.0.0.1:8000/api/admin/orders" -b admin.txt
```

## 4.6. Consideraciones

-   Los servicios deben permanecer ejecutándose simultáneamente durante
    las pruebas.
-   Las solicitudes externas deben realizarse a través del Gateway,
    utilizando el puerto 8000.
-   Los accesos directos a los microservicios están restringidos
    mediante el secreto interno administrado por Vault.
-   Para probar las funcionalidades administrativas se requiere una
    cuenta previamente registrada con el rol correspondiente.
-   Para las pruebas de pedidos y solicitudes es necesario contar con
    productos y usuarios previamente registrados en MongoDB.

------------------------------------------------------------------------



<img width="752" height="407" alt="diagrama" src="https://github.com/user-attachments/assets/66e04dd5-1990-4d04-815e-8e818ac8296e" />

