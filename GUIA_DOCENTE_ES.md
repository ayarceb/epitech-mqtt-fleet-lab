# EPITECH · Análisis docente del laboratorio MQTT recibido

## Diagnóstico del archivo original

El ZIP `mosquitto-fleet-lab.zip` incluía `README.md`, `compose.yaml`, `Dockerfile`, `requirements.txt` y `verify.py`; contenía además un `broker.zip` anidado con esencialmente los mismos archivos. Las carpetas `broker/` y `samples/` estaban **vacías**. Esto impedía construir y ejecutar el laboratorio tal como estaba documentado: faltaban `broker/mosquitto.conf`, `broker/acl`, `broker/users.lab` y `samples/p01.json`, `samples/v01.json`.

El archivo **no se distribuye a estudiantes en su estado original**. La presente versión **reconstruye** esos ficheros, sin pretender recuperar los originales. Se han preservado la arquitectura propuesta, el protocolo de evaluación en `verify.py` y el uso de Mosquitto 2.1.4. La ejecución integral Docker+Mosquitto debe validarse una vez en el ordenador del instructor antes de distribuirlo: en el entorno de revisión no había ejecutable Docker disponible.

Otra incompatibilidad afecta especialmente a Windows PowerShell: el README original usaba `mosquitto_pub -s < samples/p01.json`; el operador de entrada `<` no está implementado en PowerShell. En esta versión los JSON se empaquetan dentro de la imagen, y la publicación utiliza `-f /lab/samples/p01.json`, válido en Linux, macOS y Windows PowerShell. La verificación Python se ejecuta invocando directamente el intérprete del entorno virtual, sin cambiar ExecutionPolicy.

El healthcheck original usa `mosquitto_sub -E`, que sale al obtener la confirmación de suscripción; no necesita esperar un mensaje. Se conserva ese mecanismo con ajustes menores en los reintentos.

## Qué es exactamente este recurso

Es un **laboratorio local de mensajería MQTT basado en publicación/suscripción**. Su objetivo pedagógico es separar cuatro capas: transporte, direccionamiento, autorización y significado de las mediciones. Incluye dos identidades de publicador (`p01`, `v01`), un receptor de telemetría (`collector`) y un lector ampliado (`observer`). El broker Eclipse Mosquitto se ejecuta en Docker. Los dos registros inicialmente transmitidos son **sintéticos**, incluso el de `p01` que representa conceptualmente un sensor físico ESP32.

Este recurso **no enseña aún calibración, adquisición física, redes Wi-Fi, persistencia histórica ni InfluxDB**. Es una unidad previa para que el alumnado entienda el contrato MQTT antes de integrar el hardware que está construyendo.

## Qué demuestra cada componente

| Componente | Evidencia observable | Concepto que se evalúa |
| --- | --- | --- |
| `compose.yaml` | Servicio `broker`, puerto `127.0.0.1:18883 -> 1883` y salud | Despliegue reproducible y aislamiento local |
| `Dockerfile` | Instala Mosquitto y prepara usuarios/ACL | Broker vs aplicaciones cliente |
| `broker/mosquitto.conf` | Escucha en 1883, prohíbe anónimos, desactiva persistencia | Parámetros de servicio y seguridad mínima |
| `broker/users.lab` | Cuatro cuentas con contraseñas de demostración | Identidad autenticada |
| `broker/acl` | P01 y v01 publican solo a su propia rama; collector lee telemetría; observer lee todo el grupo | Autorización por tema y privilegio mínimo |
| `samples/*.json` | Mensajes fijos y declaradamente sintéticos | Contrato de datos y trazabilidad |
| `verify.py` | Batería de pruebas automatizadas | Evidencia verificable de routing, ACL, retain |
| `extensions/virtual_stream.py` | Emisión seriada con timestamps UTC y `seq` | Inicio de control de calidad temporal |

### El contrato de datos

```json
{
  "schema_version": 1,
  "node_id": "p01",
  "boot_id": "fixture-p01-001",
  "seq": 1,
  "measured_at": "2026-12-02T09:00:00Z",
  "variable": "temperature",
  "value": 23.4,
  "unit": "degC",
  "quality": "synthetic",
  "source": "synthetic"
}
```

`node_id` + `boot_id` + `seq` sirve como identificador de eventos para detección de duplicados; `measured_at` identifica tiempo de medición; `source` obliga a declarar procedencia (simulada/real). En esta maqueta, `quality` no contiene indicadores reales de incertidumbre ni calibración. El broker solo controla el topic y la identidad, **no valida ese JSON**; una aplicación aguas abajo debe establecer consistencia entre usuario autenticado, topic y payload.

### Modelo conceptual que debe quedar claro

- Un **topic** designa el destino lógico de un mensaje publicado: `campus/g01/p01/telemetry`.
- Un **topic filter** selecciona mensajes: `campus/g01/+/telemetry` (`+` = un nivel), `campus/g01/#` (`#` = niveles restantes).
- **QoS 1** describe entrega *al menos una vez* entre participantes MQTT, con posibilidad de duplicados; no define exactitud del sensor ni integridad científica de la serie.
- **Retained** almacena el último estado por topic, no una historia temporal. Un `online` retained puede quedar obsoleto; en una aplicación real se requieren mecanismos de frescura/Last Will/heartbeat.
- **ACL** limita las operaciones de cada identidad. Tener un nombre de usuario MQTT no convierte automáticamente en verdadero el contenido del payload.

## Compatibilidad por sistema operativo

**Ruta recomendada:** el mismo Docker Compose y los mismos comandos `mosquitto_pub`/`mosquitto_sub` para todas las plataformas. Evitar tres implementaciones distintas del laboratorio.

| Sistema | Software | Particularidad de operación |
| --- | --- | --- |
| Windows | Docker Desktop (backend Linux/WSL2), PowerShell; Python opcional | No utilizar `<`; no requerir activar `.venv`; ejecutar `py -3 -m venv .venv` y `./.venv/Scripts/python.exe` con ruta de Windows |
| macOS Intel/Apple Silicon | Docker Desktop, Terminal/zsh; Python opcional | Imagen oficial multi-arquitectura; `python3 -m venv .venv` |
| Linux | Docker Engine + Compose plugin, shell; Python opcional | Servicio Docker activo y permisos de ejecución; puede requerir `python3-venv` |

Los alumnos no necesitan instalar Mosquitto nativo, configurar archivos de servicio ni abrir puertos del campus. El Docker incluye broker y utilidades CLI. El archivo README original contenía una vía nativa opcional; se privilegia el método uniforme.

**Limitación decisiva de la topología:** el puerto solo se publica en `127.0.0.1`. Un ESP32 externo no puede conectar a ese broker aunque ambos estén en la misma red Wi-Fi; cambiar ese diseño requerirá otra actividad con una red controlada, IP accesible, firewall, credenciales únicas y TLS. No se debe cambiar la interfaz de escucha ni poner credenciales compartidas en un broker accesible a Internet por comodidad.

## Propuesta de clase: 55 minutos, con lectura preparatoria

**Lectura previa (15–20 min):** entregar `STUDENT_TUTORIAL_EN.html` o `STUDENT_TUTORIAL_EN.md`. Solicitar que anticipen los resultados de `+/telemetry` y `+/status` y expliquen por qué el publisher no necesita conocer al collector.

**Minutos 0–10:** mostrar una sola figura con los cuatro roles. Preguntar: «¿Qué sucede cuando p01 publica antes de que collector esté suscrito? ¿Qué cambiaría con retained?». No ejecutar todavía: recoger predicciones.

**Minutos 10–25:** en parejas, abrir 2 terminales, iniciar broker, suscribirse con el collector y emitir los JSON. Cambiar filtro exacto/`+`; observar qué mensajes pasan.

**Minutos 25–35:** publicar `status` con `-r`, suscribirse tarde con observer. Analizar vigencia del estado y por qué las muestras antiguas de telemetría no aparecen.

**Minutos 35–45:** intentar publicación cruzada `v01 -> p01` y explicar PUBACK `Not authorized`. Relacionar con autenticación y seguridad del futuro despliegue.

**Minutos 45–55:** formular un payload real para su ESP32 (variable, unidad, origen, timestamp, secuencia). Pedir que identifiquen qué controles aportará el gateway y cómo distinguirán paquetes perdidos, duplicados y muestras nunca producidas.

**Extensión de 15–20 min:** ejecutar `virtual_stream.py`; agregar `--drop-every 4` y estudiar vacíos de secuencia. Precisar que en este caso se inhibe *la publicación* de ciertos eventos para generar gaps: el experimento no mide pérdida de paquetes de Wi-Fi.

## Evaluación propuesta del pre-lab

Evaluación formativa (no técnica de hardware): 20 % comprensión del esquema de roles y temas; 20 % comandos reproducibles; 20 % distinción `+/telemetry` frente a `+/status`; 20 % interpretación de retain/QoS; 20 % explicación de ACL, procedencia y límites de la prueba. Evidencias: un `mqtt-first-observations.md` por equipo con salidas y respuestas breves.

Para facilitar la corrección, buscar específicamente tres resultados: dos lecturas para el collector, recepción inmediata de status retained después de suscribirse, y rechazo de publicación en topic ajeno. Las respuestas a las preguntas valen más que repetir comandos sin interpretar resultados.

## Relación con el módulo Cloud IoT

Esta práctica anticipa el circuito: `ESP32 físico -> broker MQTT -> gateway -> almacenamiento temporal (InfluxDB) -> dashboard`. En la práctica previa, solo se ejercitan las dos capas iniciales *como roles lógicos* mediante mensajes simulados. A continuación los estudiantes podrán conectar su ESP32, mantener la convención de topics, registrar `boot_id`, `seq`, unidades y tiempo UTC, evaluar cadencia/jitter/gaps, y comparar con una referencia de medición para comenzar la calibración.

**Docencia crítica:** un gráfico sobre `samples/p01.json` no representa un experimento de calibración del ESP32. No dar a esas lecturas tratamiento de mediciones. En esta versión `p01` y `v01` son *fixtures* educativos; la publicación serial por Python sigue siendo sintética.

## Checklist del instructor antes de enviar

1. Extraer el ZIP corregido, abrir la carpeta con `compose.yaml` y ejecutar `docker compose up --build --wait`.
2. Comprobar `docker compose ps`, suscripción y publicación en dos terminales.
3. Ejecutar `verify.py` con entorno virtual y comprobar todas las líneas `PASS`.
4. Probar en Windows PowerShell al menos un comando completo sin redirección `<`.
5. Confirmar que no existe otro proceso escuchando en el puerto host 18883.
6. Distribuir la guía de estudiantes y **el kit corregido**, no el ZIP original.
7. Conservar capturas del resultado esperado para resolver incidencias de instalación.
8. Recordar al alumnado que la conexión posterior de ESP32 real exige otra topología de red y credenciales seguras.

## Referencias oficiales

- OASIS: https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/mqtt-v3.1.1.html
- Mosquitto documentación y comandos: https://mosquitto.org/documentation/
- Configuración de ACL: https://mosquitto.org/man/mosquitto-conf-5.html
- Docker Compose: https://docs.docker.com/compose/
- PowerShell redirection: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection
