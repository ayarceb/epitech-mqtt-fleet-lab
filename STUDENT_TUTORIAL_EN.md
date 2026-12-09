# MQTT before connecting the ESP32
## EPITECH · Fleet IoT Deployment · Student pre-lab + hands-on worksheet

**Learning objective:** by the end of this exercise you should be able to explain and demonstrate why a publisher sends data to a **broker**, how a subscriber selects messages using a **topic filter**, what **QoS 1** and **retained messages** mean, and why **authorization** is independent of the JSON body.

**Format:** 15–20 min reading + 25–35 min hands-on (individual or pairs). **Materials:** one laptop, two terminal tabs and Docker. No ESP32, external MQTT server or cloud account is necessary. Python 3.10+ is needed only for the automated verifier and the optional virtual-stream extension.

> **Critical distinction.** The node `p01` represents the *role* of a physical ESP32 publisher; it is not connected to a physical ESP32 in this exercise. `p01` and `v01` both transmit **synthetic, prerecorded** sample readings. An MQTT `node_id` is an addressing/identity field, not evidence that a sensor made the measurement.

---

## 1. Understand the system before using it

### The four roles

```text
 [p01: simulated ESP32 publisher] --- PUBLISH: campus/g01/p01/telemetry ---\
                                                                         \
                                                                          > [ MOSQUITTO BROKER ]
                                                                         /            |          \
 [v01: virtual-node publisher] ------ PUBLISH: campus/g01/v01/telemetry -/             |           \
                                                                                       |            \
                                                +/telemetry subscription               |     # subscription
                                                                                       v              v
                                                                                 [COLLECTOR]      [OBSERVER]
                                                                                 telemetry       telemetry + status
```

A **publisher** (producer) sends a message to a named *topic*. A **broker** receives it, checks authentication/permissions and routes the message to eligible subscribers. A **subscriber** (consumer) declares one or more *topic filters*. The producer does not have to know where a consumer is running. MQTT uses a publish/subscribe model over a network connection; it is not an HTTP REST request to a web page.

### MQTT vocabulary

| Term | Operational meaning here | What you will test |
| --- | --- | --- |
| **Broker** | Mosquitto MQTT service between clients | Both nodes send to the same broker |
| **Publisher** | Authenticated client sending a message | `p01` or `v01` sends telemetry |
| **Subscriber** | Client selecting a topic/filter | `collector` reads telemetry |
| **Topic** | Exact hierarchy attached to each published message | `campus/g01/p01/telemetry` |
| **Topic filter** | Selector used by a subscriber | `campus/g01/+/telemetry` |
| **Payload** | Bytes associated with a topic; this lab uses JSON | `value`, `unit`, `measured_at`, etc. |
| **QoS 1** | *At least once* delivery procedure with acknowledgement | Duplicate messages can still occur |
| **Retain** | Store the *last* message on a given topic for future subscribers | Late observer sees `online` status |
| **ACL** | Access control list: who can read/write which topics | `v01` cannot publish under `p01` |

### The topic hierarchy

The full topic `campus/g01/p01/telemetry` contains four levels:

```text
campus / g01 / p01 / telemetry
  site    team   node   data stream
```

Three filters make different predictions:

- `campus/g01/p01/telemetry` — only this exact node and stream.
- `campus/g01/+/telemetry` — telemetry from **one arbitrary node** (`+` represents exactly one level).
- `campus/g01/#` — everything under this group (`#` matches zero or more remaining levels).

**Important:** a broker also enforces authorization. A filter may logically match a topic, yet an ACL can prevent delivery. A publisher must use a concrete topic; `+` and `#` are for subscription filters, not publish targets.

### Why QoS and retain are different

With **QoS 0**, delivery is best effort. With **QoS 1**, the MQTT sender expects acknowledgement and retry behavior can lead to duplicates. It does **not** make a physical sensor infallible, establish measurement accuracy or guarantee end-to-end data completeness. **Retain** is an independent flag: it controls whether the broker saves the most recent message for a topic. It is suitable here for last-known `online` state, and intentionally disabled for the two historical telemetry fixtures.

---

## 2. Open the correct terminal for your operating system

| Your laptop | Terminal | Docker setup | Python command (optional) |
| --- | --- | --- | --- |
| **Windows 10/11** | **PowerShell** in Windows Terminal or VS Code | Docker Desktop, Linux containers/WSL 2 backend | `py -3` (or `python`) |
| **macOS** (Intel / Apple Silicon) | Terminal.app or VS Code terminal | Docker Desktop | `python3` |
| **Linux** (Ubuntu, Debian, etc.) | Bash or another shell | Docker Engine plus Docker Compose v2 plugin; running daemon | `python3` |

Docker's official Mosquitto image supports x86-64 and ARM64, including Apple Silicon. You can use a shell integrated into VS Code, as long as it can invoke `docker compose`.

Unzip **EPITECH_MQTT_Lab_Corregido.zip**. Use **Open Folder in Terminal** or `cd` to navigate to the extracted folder containing `compose.yaml`. On Windows, confirm your current folder with `Get-Location`; on Linux/macOS, run `pwd`.

**Preflight** — type these same commands on all three platforms:

```text
docker --version
docker compose version
```

If Docker is not running, start Docker Desktop (Windows/macOS), or start the Docker Engine on Linux. All commands in Sections 3–6 are single-line and work in PowerShell, Bash and zsh.

**Why there is no `< file.json` command:** Bash and zsh support redirecting a file into a program's standard input that way; PowerShell does not. This lab uses `mosquitto_pub -f /lab/samples/...` instead, which works on all three operating systems because the fixture files are bundled **inside** the Docker image.

---

## 3. Start the broker

From the kit's root folder:

```text
docker compose up --build --wait
```

Docker downloads the `eclipse-mosquitto:2.1.4-alpine` image (first launch), builds the classroom configuration and starts the broker. The service runs detached after `--wait`. Confirm:

```text
docker compose ps
```

**Expected:** the `broker` service is running/healthy. Note the port mapping:

```text
YOUR LAPTOP: 127.0.0.1:18883  -->  DOCKER CONTAINER: :1883
```

`1883` is the MQTT listener **inside** the container. `18883` is the host port used by the local Python verifier. The `127.0.0.1` binding protects this introductory lab from incoming connections from other computers; an ESP32 on the campus Wi-Fi cannot access this localhost-only service.

---

## 4. Exercise A — two publishers, one collector

Open **two terminals**, both inside the same extracted folder.

**Terminal A: subscribe BEFORE sending**

```text
docker compose exec broker mosquitto_sub -h 127.0.0.1 -V 311 -q 1 -u collector -P lab-collector -t 'campus/g01/+/telemetry' -v -C 2
```

It will appear to be doing nothing. This is expected: it is waiting for new messages. In **Terminal B**, publish one message for each node:

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 311 -q 1 -u p01 -P lab-p01 -t campus/g01/p01/telemetry -f /lab/samples/p01.json
```

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 311 -q 1 -u v01 -P lab-v01 -t campus/g01/v01/telemetry -f /lab/samples/v01.json
```

**Expected:** Terminal A prints exactly two topics followed by their JSON bodies and exits. Identify which part of the output is **routing metadata** (topic) and which part is the **measurement payload** (JSON).

How to read the command:

- `docker compose exec broker` — execute a CLI inside the already-running broker container.
- `mosquitto_sub` / `mosquitto_pub` — MQTT subscriber / publisher programs.
- `-h 127.0.0.1` — broker as seen from *inside the container*.
- `-V 311` — MQTT version 3.1.1.
- `-q 1` — request QoS 1.
- `-u ... -P ...` — username and password used to authenticate; **lab-only values**.
- `-t ...` — topic or topic filter.
- `-f ...` — publish the contents of the specified file.
- `-v` — subscriber prints topics as well as messages.
- `-C 2` — subscriber exits after two received messages.

**Predict and test:** rerun the subscription with `-t 'campus/g01/p01/telemetry' -C 1`; republish both fixtures in Terminal B. Which message is delivered? What happens if you subscribe *after* publishing non-retained telemetry?

---

## 5. Exercise B — retained status and late subscribers

Suppose a dashboard opens **after** a device last reported its state. We would like it to display the latest status rather than waiting until the next status publication. Publish `v01`'s state as **retained**:

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 311 -q 1 -r -u v01 -P lab-v01 -t campus/g01/v01/status -f /lab/samples/v01_status.json
```

Now subscribe *after* that publication:

```text
docker compose exec broker mosquitto_sub -h 127.0.0.1 -V 311 -q 1 -u observer -P lab-observer -t 'campus/g01/+/status' -v -C 1
```

**Expected:** `v01`'s last state arrives immediately. The `-r` switch is the retained flag. Your earlier telemetry messages will **not** appear automatically because they were non-retained and no message history is stored by this lab.

**Questions:** does retained state mean the device is online *right now*? What extra mechanism (e.g. expiry, heartbeats, Last Will) would help assess freshness? What could go wrong if an `online` message remained retained after an unexpected disconnect?

---

## 6. Exercise C — prove that the broker enforces access control

`v01` owns `campus/g01/v01/...`; it cannot impersonate `p01` by publishing to `campus/g01/p01/...`. Try:

```text
docker compose exec -T broker mosquitto_pub -h 127.0.0.1 -V 5 -q 1 -d -u v01 -P lab-v01 -t campus/g01/p01/telemetry -m denied
```

**Expected:** a rejected publish, MQTT 5 `PUBACK` reason `0x87 / 135`, **Not authorized**. An error/exit status is a successful observation for this particular test. MQTT 5 is used here because it exposes explicit publish acknowledgement reason codes; the normal reading exercise uses MQTT 3.1.1.

The ACL is checked using the authenticated **username and requested topic**. This laboratory configuration does not inspect arbitrary JSON content. A producer with write permission to `v01` could submit a misleading JSON body containing `"node_id":"p01"` unless **your application code** validates the consistency of topic, username and payload.

**Question:** should a gateway trust just the topic name, just the JSON field `node_id`, or an authenticated identity *plus* a schema validation policy? Explain.

---

## 7. Automated test (recommended before class / team demo)

To use the Python verifier, first install Python 3.10 or later. Do **not** change Windows PowerShell execution policies just to activate a virtual environment. You can call its Python interpreter directly:

**Windows PowerShell**:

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

**Expected:** a series of `PASS` lines verifying routes, allowed/forbidden topics, no anonymous login, late retained subscriptions, and restrictions on the collector. Keep a screenshot or a short copy of the output in your report. If the verifier reports a timeout, ensure the broker is healthy (`docker compose ps`) and that your port is not blocked or changed.

---

## 8. Extension — generate an actual synthetic time series

The fixed JSON fixtures were written beforehand; their `measured_at` timestamps are historical. **Do not compute network latency using their timestamps.** Instead, create timestamped MQTT publications using the virtual publisher in this kit.

**Terminal A:** read 10 `v01` telemetry events:

```text
docker compose exec broker mosquitto_sub -h 127.0.0.1 -V 311 -q 1 -u collector -P lab-collector -t 'campus/g01/v01/telemetry' -v -C 10
```

**Terminal B — Windows PowerShell:**

```powershell
.\.venv\Scripts\python.exe extensions/virtual_stream.py --count 10 --interval 1
```

**Terminal B — Linux or macOS:**

```sh
.venv/bin/python extensions/virtual_stream.py --count 10 --interval 1
```

Every publication has a UTC timestamp, an increasing sequence number and a unique `boot_id`. The numeric values are mathematically synthesized and include small pseudo-random variability. No calibration has occurred. To explore missing sequence IDs, change `--count 10` to `--count 12` and add `--drop-every 4`; expect **9** received publications. **Interpretation:** those gaps are intentionally suppressed publications, not demonstrated Wi-Fi packet loss. Re-run the collector with `-C 9` to match this test.

A useful event identifier is `(node_id, boot_id, seq)`. With QoS 1, use this identifier in downstream processing to avoid storing duplicates as separate measurements.

---

## 9. Your pre-class deliverable: a short Markdown field note

Create a file called **`mqtt-first-observations.md`** and include:

1. A four-box diagram showing producer(s), broker, collector/observer, and topic labels.
2. A table with at least four MQTT messages: publisher identity, topic, payload field `source`, QoS, retained yes/no, and whether the collector receives it.
3. Screenshots or copied terminal output for Exercise A (two readings), B (late retained status), and C (unauthorized publish).
4. A 100–150 word explanation of the differences between a **topic filter**, **QoS 1**, **retained status**, and **authorization**.
5. A proposed real-ESP32 JSON sample with meaningful unit, UTC timestamp, `boot_id`, `seq`, and measurement provenance. State how you would verify its values against a reference instrument.

**Self-check questions:**

- If no subscriber is connected when a non-retained telemetry message is published, can a new subscriber retrieve it by subscribing later?
- Does QoS 1 mean "exactly once" or "at least once"?
- Why can `collector` read telemetry from two nodes using a single subscription?
- Why can an observer use `campus/g01/#` yet remain unable to publish?
- What information is **not** guaranteed by a valid MQTT message (sensor calibration, physical provenance, freshness)?

---

## 10. Reset, clean up, and what comes next

Reset the in-memory retained state (the broker restarts with a clean memory):

```text
docker compose restart broker
```

Stop the lab completely:

```text
docker compose down
```

**Next module step:** replace synthetic `p01` with a physically measured ESP32 telemetry stream and retain the same topic contract, add real firmware `boot_id`/`seq`, compare observed data with an independent reference, and route it through a gateway to InfluxDB and a dashboard. A real device on Wi-Fi requires a broker reachable on the network, unique credentials and suitable transport security. The present `127.0.0.1` configuration is intentionally **not** that shared network deployment.

**References:** [OASIS MQTT 3.1.1](https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/mqtt-v3.1.1.html), [Mosquitto docs](https://mosquitto.org/documentation/), [Docker Compose](https://docs.docker.com/compose/).
