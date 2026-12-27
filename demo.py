"""Run the trend adapter against a temporary loopback-only Modbus simulator."""
import argparse
import csv
import json
import math
import socket
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from adapter import read_exact


def simulate(listener, errors):
    try:
        with listener.accept()[0] as peer:
            peer.settimeout(5)
            for index in range(5):
                tid, protocol, length, unit = struct.unpack('>HHHB', read_exact(peer, 7))
                if protocol != 0 or length != 6 or unit != 1:
                    raise ValueError('unexpected Modbus header')
                if read_exact(peer, 5) != struct.pack('>BHH', 4, 100, 1):
                    raise ValueError('unexpected read request')
                value = (12, 14, 18, 15, 13)[index]
                peer.sendall(struct.pack('>HHHBBBh', tid, 0, 5, unit, 4, 2, value))
    except Exception as exc:
        errors.append(type(exc).__name__)


def run_demo(output):
    errors = []
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(10)
        port = listener.getsockname()[1]
        thread = threading.Thread(target=simulate, args=(listener, errors), daemon=True)
        thread.start()
        with tempfile.TemporaryDirectory() as temp:
            config = dict(host='127.0.0.1', port=port, unit_id=1, function=4,
                          address=100, scale_factor=0.1, signal_unit='mm/s',
                          poll_interval_s=0.1, samples=5, jitter_fraction=0.5,
                          timeout_s=2, asset_id='DEMO-101', measurement_point_id='motor_de_h',
                          output_directory=str(output))
            config_path = Path(temp) / 'config.json'
            config_path.write_text(json.dumps(config), encoding='utf-8')
            subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('adapter.py')),
                            str(config_path), '--windows', '1'], check=True, timeout=15,
                           capture_output=True)
        thread.join(6)
        if thread.is_alive() or errors:
            raise RuntimeError('simulator did not finish successfully')
    files = list(output.glob('capture-*/*.csv'))
    if len(files) != 1:
        raise RuntimeError('expected one complete capture')
    with files[0].open(encoding='utf-8', newline='') as stream:
        values = [float(row[0]) for row in csv.reader(stream)]
    metadata = json.loads(files[0].with_name(files[0].stem + '_metadata.json').read_text(encoding='utf-8'))
    if len(values) != 5 or not all(math.isclose(a, b) for a, b in zip(values, (1.2, 1.4, 1.8, 1.5, 1.3))):
        raise RuntimeError('unexpected scaled values')
    if metadata['signal_unit'] != 'mm/s' or metadata['measurement']['asset_id'] != 'DEMO-101':
        raise RuntimeError('unexpected metadata')
    return dict(ok=True, simulated=True, samples=len(values), unit=metadata['signal_unit'],
                values=values, sampling_rate=metadata['sampling_rate'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='New directory in which to retain the capture')
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        result = run_demo(args.output.resolve())
    else:
        with tempfile.TemporaryDirectory() as temp:
            result = run_demo(Path(temp))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
