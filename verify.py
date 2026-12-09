"""Verify the fleet topic contract against the local classroom broker."""

import argparse
from collections import Counter
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
from queue import Empty, Queue

import paho.mqtt.client as mqtt


ROOT = "campus/g01"
TELEMETRY = f"{ROOT}/+/telemetry"
STATUS = f"{ROOT}/+/status"
SAMPLES = Path(__file__).resolve().with_name("samples")
TIMEOUT = 4
QUIET_WINDOW = 0.35


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def receive(queue, description):
    try:
        return queue.get(timeout=TIMEOUT)
    except Empty:
        raise RuntimeError(f"Timed out waiting for {description}") from None


class Session:
    def __init__(self, user):
        self.user = user
        self.connections = Queue()
        self.subacks = Queue()
        self.pubacks = Queue()
        self.messages = Queue()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
        self.client.connect_timeout = TIMEOUT
        if user is not None:
            self.client.username_pw_set(user, f"lab-{user}")
        self.client.on_connect = lambda _c, _u, _flags, reason, _p: self.connections.put(reason)
        self.client.on_subscribe = lambda _c, _u, mid, reasons, _p: self.subacks.put((mid, reasons))
        self.client.on_publish = lambda _c, _u, mid, reason, _p: self.pubacks.put((mid, reason))
        self.client.on_message = lambda _c, _u, msg: self.messages.put((msg.topic, msg.payload, msg.retain))

    @contextmanager
    def connect(self, port, *, expected=0):
        self.client.connect("127.0.0.1", port)
        self.client.loop_start()
        try:
            reason = receive(self.connections, f"CONNACK for {self.user or 'anonymous'}")
            check(reason == expected, f"Unexpected CONNACK for {self.user}: {reason}")
            yield self
        finally:
            self.client.disconnect()
            self.client.loop_stop()

    def subscribe(self, topic_filter, *, include_retained=False):
        # For live tests, ignore status left over from a previous run.
        options = mqtt.SubscribeOptions(qos=1, retainHandling=0 if include_retained else 2)
        result, mid = self.client.subscribe(topic_filter, options=options)
        check(result == mqtt.MQTT_ERR_SUCCESS, f"Could not send subscription: {topic_filter}")
        ack_mid, reasons = receive(self.subacks, f"SUBACK for {topic_filter}")
        check(ack_mid == mid and len(reasons) == 1 and not reasons[0].is_failure,
              f"Subscription failed for {self.user}: {topic_filter}: {reasons}")

    def publish(self, topic, payload, *, retain=False, denied=False):
        info = self.client.publish(topic, payload, qos=1, retain=retain)
        check(info.rc == mqtt.MQTT_ERR_SUCCESS, f"Could not send publish: {topic}")
        mid, reason = receive(self.pubacks, f"PUBACK for {topic}")
        expected = reason == 0x87 if denied else not reason.is_failure
        check(mid == info.mid and expected, f"Unexpected PUBACK for {self.user} → {topic}: {reason}")

    def expect(self, label, expected):
        observed = Counter(receive(self.messages, label) for _ in expected)
        check(observed == Counter(expected), f"{label}: expected {expected!r}, got {observed!r}")
        try:
            unexpected = self.messages.get(timeout=QUIET_WINDOW)
        except Empty:
            print(f"PASS  {label}")
        else:
            raise RuntimeError(f"{label}: unexpected message {unexpected!r}")


def run(port):
    with ExitStack() as stack:
        def connect(user, **options):
            return stack.enter_context(Session(user).connect(port, **options))

        p01 = connect("p01")
        v01 = connect("v01")
        collector = connect("collector")
        exact = connect("collector")
        broad_collector = connect("collector")
        status = connect("observer")
        group = connect("observer")
        collector.subscribe(TELEMETRY)
        exact.subscribe(f"{ROOT}/p01/telemetry")
        broad_collector.subscribe(f"{ROOT}/#")
        status.subscribe(STATUS)
        group.subscribe(f"{ROOT}/#")

        readings = []
        statuses = []
        for node in (p01, v01):
            node_id = node.user
            payload = (SAMPLES / f"{node_id}.json").read_bytes().strip()
            reading = json.loads(payload)
            check(reading["node_id"] == node_id and reading["source"] == "synthetic",
                  f"{node_id}: classroom fixture must have matching identity and synthetic provenance")
            telemetry_topic = f"{ROOT}/{node_id}/telemetry"
            node.publish(telemetry_topic, payload)
            readings.append((telemetry_topic, payload, False))

            status_topic = f"{ROOT}/{node_id}/status"
            state = json.dumps({"schema_version": 1, "node_id": node_id, "state": "online"}).encode()
            node.publish(status_topic, state, retain=True)
            statuses.append((status_topic, state, False))

        v01.publish(f"{ROOT}/p01/telemetry", b"denied: wrong node", denied=True)
        collector.publish(f"{ROOT}/v01/telemetry", b"denied: read-only collector", denied=True)
        p01.publish(f"{ROOT}/p01/command", b"denied: commands disabled", denied=True)
        print("PASS  broker returns Not authorized for cross-node writes, collector writes and commands")

        collector.expect("same +/telemetry filter receives both readings with synthetic provenance, no status", readings)
        exact.expect("exact telemetry filter receives only p01", readings[:1])
        broad_collector.expect("collector read ACL still excludes status with a broad filter", readings)
        status.expect("+/status receives status only", statuses)
        group.expect("group # receives both streams and none of the denied publishes", readings + statuses)

        late = connect("observer")
        late.subscribe(f"{ROOT}/#", include_retained=True)
        late.expect("late observer receives retained status only, not historical telemetry",
                    [(topic, payload, True) for topic, payload, _ in statuses])

    with Session(None).connect(port, expected=0x87):
        print("PASS  broker refuses anonymous connections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18883, help="local broker port (default: 18883)")
    args = parser.parse_args()
    try:
        run(args.port)
    except (OSError, RuntimeError) as error:
        parser.exit(1, f"FAIL  {error}\n")
