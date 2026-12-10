# EPITECH · MQTT fleet lab · corrected cross-platform classroom kit

**Purpose.** An isolated, reproducible introduction to MQTT using Eclipse Mosquitto, two *synthetic* nodes (`p01`, `v01`), a telemetry collector, and a read-only observer. `p01` is **a stand-in for** an ESP32; this kit DOES NOT connect a physical sensor. The initial `p01` and `v01` readings are both fabricated examples. The `node_id` describes the authenticated MQTT route, not a sensor's physical provenance.

**Platform support.** Docker Desktop + Compose v2 on Windows PowerShell, macOS (Intel/Apple Silicon) and Docker Engine + Compose plugin on Linux. All core commands are identical across those terminals: they do not depend on Bash input redirection (`<`). Python 3.10+ is optional for manual experiments and required for `verify.py`/the virtual stream extension.

**Start from this directory** (the folder containing `compose.yaml`):

```text
docker compose version
docker compose up --build --wait
docker compose ps
```

The broker is accessible on **host 127.0.0.1:18883** and **container 127.0.0.1:1883**. The host binding is intentional: an ESP32 on the Wi-Fi network **cannot connect to this lab as configured**. Credentials are disposable and communication is plaintext MQTT limited to the local computer. Do not expose port 18883 publicly or reuse these credentials.

## Classroom slides

[Download the PowerPoint: MQTT on Ubuntu WSL](docs/LUWA_MQTT_on_Ubuntu_WSL.pptx) (13 slides, in English). It walks through the Mosquitto practice and shows how to generate a synthetic stream from an ESP32 recording. When using this repository, start in its root directory (the one containing `compose.yaml`) rather than the example ZIP path shown on slide 5.

## Manual MQTT experiment (works unchanged on Windows PowerShell, macOS Terminal, Linux shell)

**Terminal A:** subscribe before publishing. This waits for two telemetry messages then exits:

```text
docker compose exec broker mosquitto_sub -h 127.0.0.1 -V 311 -q 1 -u collector -P lab-collector -t 'campus/g01/+/telemetry' -v -C 2
```

**Terminal B:** publish `p01` and `v01` readings (sample JSON files are copied *inside* the container at build time):

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 311 -q 1 -u p01 -P lab-p01 -t campus/g01/p01/telemetry -f /lab/samples/p01.json
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 311 -q 1 -u v01 -P lab-v01 -t campus/g01/v01/telemetry -f /lab/samples/v01.json
```

Expected: Terminal A receives **two distinct topic + JSON payload lines**. The `+` wildcard matches exactly one topic level. `-V 311` requests MQTT 3.1.1; `-q 1` requests QoS 1; `-C 2` stops after two messages; `-v` prints topics with payloads.

**Publish a retained status** in Terminal B:

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 311 -q 1 -r -u v01 -P lab-v01 -t campus/g01/v01/status -f /lab/samples/v01_status.json
```

**Terminal A, after status was published:** subscribe late and retrieve it immediately:

```text
docker compose exec broker mosquitto_sub -h 127.0.0.1 -V 311 -q 1 -u observer -P lab-observer -t 'campus/g01/+/status' -v -C 1
```

The late subscriber gets one saved **current status**; it does not get the prior non-retained telemetry readings.

**Attempt an unauthorized write** (expected rejection; MQTT 5 makes the PUBACK reason visible):

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 5 -q 1 -d -u v01 -P lab-v01 -t campus/g01/p01/telemetry -m denied
```

Expected MQTT 5 PUBACK reason: `0x87` (`Not authorized`, decimal 135). No reading reaches the collector. Mosquitto checks the **authenticated username and topic ACL**. It does **not** validate the `node_id` value inside arbitrary JSON, so the application must separately enforce its data schema and provenance.

## Run the automated tests (Python 3.10+)

**Windows PowerShell** — use the venv interpreter directly, so no execution-policy changes or activation are required:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe verify.py
```

**macOS / Linux**:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python verify.py
```

Tests cover wildcard routing, exact subscription, ACL restrictions, status vs telemetry, retained messages, unauthorized cross-node writes, and rejection of anonymous connections.

## Topics and authorization

| Topic | Publisher | Reader | Policy |
| --- | --- | --- | --- |
| `campus/g01/p01/telemetry` | `p01` only | `collector`, `observer` | QoS 1, non-retained |
| `campus/g01/v01/telemetry` | `v01` only | `collector`, `observer` | QoS 1, non-retained |
| `campus/g01/p01/status` | `p01` only | `observer` | QoS 1, can be retained |
| `campus/g01/v01/status` | `v01` only | `observer` | QoS 1, can be retained |
| `campus/g01/<node>/command` | Not authorized | Not authorized | Commands deliberately disabled |

`collector` may subscribe to `campus/g01/+/telemetry`; `observer` may subscribe to `campus/g01/#`. Wildcards are for **subscriptions**, not individual publishing topics. Retain stores the last payload for each topic, not a historical series. QoS 1 is *at least once*, so duplicate deliveries are possible; application-level IDs such as `(node_id, boot_id, seq)` permit deduplication.

## Virtual stream extension (optional)

Requires the Python dependency above. Start an observer, then run:

```text
# Windows PowerShell:
.\.venv\Scripts\python.exe extensions/virtual_stream.py --count 10 --interval 1
# macOS/Linux:
.venv/bin/python extensions/virtual_stream.py --count 10 --interval 1
```

This produces synthetic `v01` time series with new measurement timestamps and increasing sequence numbers. Each value is invented; the script provides a working MQTT producer, not calibration evidence.

## Troubleshooting

- `docker: command not found`: install Docker Desktop (Windows/macOS) or Docker Engine + Compose v2 (Linux).
- `Cannot connect to the Docker daemon`: start Docker Desktop / the Linux Docker service.
- `no configuration file provided`: enter the extracted folder containing `compose.yaml`.
- `bind: address already in use`: some local process already occupies TCP port 18883. Stop that process, or change the **host side** of `127.0.0.1:18883:1883` and pass the new `--port` to `verify.py`.
- Nothing appears in the telemetry subscriber: subscribe first; samples are **not retained**. Re-run the publisher.
- `Not authorized` when publishing to another node: expected topic-level ACL protection.
- `py` not recognized on Windows: install Python with the launcher, or use `python` instead of `py -3`.
- `python3 -m venv` missing on Ubuntu/Debian: install the distribution's `python3-venv` package.
- Files edited after the image was built: rerun `docker compose up --build --wait` to copy changes into the container.

## Stop / reset

```text
docker compose restart broker  # resets retained state: persistence is disabled
docker compose down            # stop and remove the classroom container
```

`restart` and `down` are alternatives depending on whether you want a fresh broker or to end the lab.

## Links

- [STUDENT_TUTORIAL_EN.md](STUDENT_TUTORIAL_EN.md) — full prereading and worksheet (English)
- [GUIA_DOCENTE_ES.md](GUIA_DOCENTE_ES.md) — interpretation, risks, instructor sequence (Spanish)
- [Mosquitto](https://mosquitto.org/documentation/)
- [MQTT 3.1.1 standard](https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/mqtt-v3.1.1.html)
- [Docker Compose](https://docs.docker.com/compose/)

**Provenance.** The ZIP received by the instructor lacked `broker/mosquitto.conf`, `broker/acl`, `broker/users.lab` and the `samples/*.json` fixtures referenced by its own Dockerfile, README and verifier. Those files have been **reconstructed** in this corrected kit to match the stated contract, not recovered from the missing original files. The original automated verification logic has been retained.
