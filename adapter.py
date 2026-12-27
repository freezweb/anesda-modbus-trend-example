"""Read-only Modbus/TCP trend capture. No device writes or server imports."""
import argparse
import csv
import json
import math
import os
import re
import socket
import struct
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


def read_exact(sock, size):
    result = bytearray()
    while len(result) < size:
        chunk = sock.recv(size - len(result))
        if not chunk:
            raise OSError('connection closed during Modbus response')
        result.extend(chunk)
    return bytes(result)


def read_register(sock, transaction, unit, function, address):
    if function not in (3, 4) or not 0 <= address <= 65535:
        raise ValueError('only one holding/input register may be read')
    pdu = struct.pack('>BHH', function, address, 1)
    sock.sendall(struct.pack('>HHHB', transaction, 0, len(pdu) + 1, unit) + pdu)
    tid, protocol, length, response_unit = struct.unpack('>HHHB', read_exact(sock, 7))
    if (tid, protocol, response_unit) != (transaction, 0, unit) or not 2 <= length <= 254:
        raise ValueError('invalid Modbus/TCP response header')
    response = read_exact(sock, length - 1)
    if len(response) != 4 or response[0] != function or response[1] != 2:
        raise ValueError('invalid or exception Modbus response')
    return struct.unpack('>h', response[2:])[0]


def validate(c):
    for key in ('function', 'address', 'unit_id', 'port', 'samples'):
        if type(c[key]) is not int:
            raise ValueError('integer required for ' + key)
    for key in ('scale_factor', 'poll_interval_s', 'jitter_fraction', 'timeout_s'):
        if type(c[key]) not in (int, float) or not math.isfinite(c[key]):
            raise ValueError('finite number required for ' + key)
    if not isinstance(c['host'], str) or not c['host'].strip():
        raise ValueError('host required')
    for key in ('asset_id', 'measurement_point_id'):
        value = c[key]
        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,98}[A-Za-z0-9_-]|[A-Za-z0-9]', value):
            raise ValueError('invalid ' + key)
        if value.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *('COM'+str(i) for i in range(1,10)), *('LPT'+str(i) for i in range(1,10))}:
            raise ValueError('reserved ' + key)
    if c['function'] not in (3, 4) or not 0 <= c['address'] <= 65535:
        raise ValueError('invalid read function or zero-based PDU address')
    if not 1 <= c['unit_id'] <= 247 or not 1 <= c['port'] <= 65535:
        raise ValueError('invalid unit or port')
    if c['signal_unit'] not in ('g', 'm/s2', 'mm/s', 'm/s'):
        raise ValueError('unsupported engineering unit')
    if not math.isfinite(c['scale_factor']) or c['scale_factor'] == 0:
        raise ValueError('scale_factor must be finite and nonzero')
    if not 0.05 <= c['poll_interval_s'] <= 3600 or not 3 <= c['samples'] <= 100000:
        raise ValueError('invalid interval or sample count')
    if not 0 < c['jitter_fraction'] <= 0.5 or not 0 < c['timeout_s'] <= 60:
        raise ValueError('invalid jitter or timeout')
    return c


def capture(c, sock, clock=time.monotonic, sleep=time.sleep, utcnow=lambda: datetime.now(timezone.utc)):
    values, stamps = [], []
    start = clock()
    acquired_at = None
    for i in range(c['samples']):
        delay = start + i * c['poll_interval_s'] - clock()
        if delay > 0:
            sleep(delay)
        value = read_register(sock, i % 65536, c['unit_id'], c['function'], c['address'])
        stamp = clock()
        if acquired_at is None:
            acquired_at = utcnow().isoformat()
        if stamps and abs((stamp - stamps[-1]) / c['poll_interval_s'] - 1) > c['jitter_fraction']:
            raise ValueError('poll cadence outside tolerance; discard entire window')
        values.append(value * c['scale_factor'])
        stamps.append(stamp)
    rate = (len(stamps) - 1) / (stamps[-1] - stamps[0])
    metadata = {'sampling_rate': rate, 'signal_unit': c['signal_unit'], 'measurement': {
        'asset_id': c['asset_id'], 'measurement_point_id': c['measurement_point_id'],
        'acquired_at': acquired_at, 'declared_by': 'modbus-trend-adapter'},
        'source': 'Modbus/TCP signed int16, engineering values scaled before export',
        'register_pdu_address': c['address'], 'function': c['function'],
        'scale_factor_applied': c['scale_factor']}
    return values, metadata


def publish(directory, values, metadata):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    name = 'capture-' + uuid.uuid4().hex
    staging = directory / ('.' + name)
    final = directory / name
    staging.mkdir()
    # The directory rename exposes the complete pair together on the same filesystem.
    try:
        with (staging / (name + '.csv')).open('x', newline='', encoding='utf-8') as f:
            csv.writer(f).writerows((format(v, '.12g'),) for v in values)
            f.flush(); os.fsync(f.fileno())
        with (staging / (name + '_metadata.json')).open('x', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, allow_nan=False)
            f.write('\n'); f.flush(); os.fsync(f.fileno())
        staging.rename(final)
    except Exception:
        for path in staging.iterdir():
            path.unlink()
        staging.rmdir()
        raise
    return final / (name + '.csv')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--windows', type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.windows <= 10000:
        parser.error('--windows must be between 1 and 10000')
    c = validate(json.loads(args.config.read_text(encoding='utf-8')))
    completed, failures = 0, 0
    while completed < args.windows:
        try:
            with socket.create_connection((c['host'], c['port']), timeout=c['timeout_s']) as sock:
                values, metadata = capture(c, sock)
        except (OSError, ValueError):
            failures += 1
            if failures >= 3:
                raise
            time.sleep(2 ** (failures - 1))
            continue
        print(publish(c['output_directory'], values, metadata))
        completed += 1
        failures = 0


if __name__ == '__main__':
    main()
