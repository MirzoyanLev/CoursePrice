"""Проверка контрольных сумм поставляемого набора данных."""
import argparse
import hashlib
import json
from pathlib import Path


def verify(raw_dir):
    folder = Path(raw_dir).resolve()
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    results = []
    for row in manifest['files']:
        file = folder / row['file']
        valid = file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == row['sha256']
        results.append({'file':row['file'], 'ok':valid})
    return {'ok':all(x['ok'] for x in results) and bool(results), 'files':results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw_dir', type=Path, nargs='?', default=Path(__file__).resolve().parents[1]/'data'/'raw')
    args = parser.parse_args()
    result = verify(args.raw_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
