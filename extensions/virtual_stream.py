"""Publish synthetic v01 readings to the local MQTT classroom broker.

Examples:
  python extensions/virtual_stream.py --count 10 --interval 1
  python extensions/virtual_stream.py --count 20 --interval 0.3 --drop-every 5
"""

import argparse
from datetime import datetime, timezone
import json
from math import sin
import random
import time
from uuid import uuid4

import paho.mqtt.client as mqtt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=18883)
    parser.add_argument('--count', type=int, default=10)
    parser.add_argument('--interval', type=float, default=1.0)
    parser.add_argument('--drop-every', type=int, default=0, help='skip a publish every N sequence IDs (simulate missing readings)')
    args = parser.parse_args()
    if args.count < 1 or args.interval < 0 or args.drop_every < 0:
        parser.error('count must be >=1 and interval/drop-every must be nonnegative')

    rng = random.Random(12)
    boot_id = f'virtual-{uuid4().hex[:8]}'
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
    client.username_pw_set('v01', 'lab-v01')
    client.connect(args.host, args.port, keepalive=30)
    client.loop_start()
    try:
        for seq in range(1, args.count + 1):
            value = 23 + 1.4 * sin(seq / 3) + rng.gauss(0, 0.15)
            payload = {
                'schema_version': 1,
                'node_id': 'v01',
                'boot_id': boot_id,
                'seq': seq,
                'measured_at': datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
                'variable': 'temperature',
                'value': round(value, 3),
                'unit': 'degC',
                'quality': 'synthetic',
                'source': 'synthetic',
            }
            if args.drop_every and seq % args.drop_every == 0:
                print(f'SKIP seq={seq} (intentional missing MQTT publication)')
            else:
                info = client.publish('campus/g01/v01/telemetry', json.dumps(payload), qos=1, retain=False)
                info.wait_for_publish(timeout=5)
                if not info.is_published():
                    raise RuntimeError(f'publication not confirmed for seq={seq}')
                print(f'SENT seq={seq} value={payload["value"]} degC source=synthetic')
            if seq < args.count:
                time.sleep(args.interval)
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == '__main__':
    main()
