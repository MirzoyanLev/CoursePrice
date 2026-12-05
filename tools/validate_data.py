"""Проверка входного CSV без доступа к рабочей базе."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from courseprice.ingest import parse_csv


def inspect_file(path, kind):
    rows, errors = parse_csv(Path(path).read_text(encoding='utf-8-sig'), kind)
    return {'valid': len(rows), 'rejected': len(errors), 'errors': errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['catalog','history'])
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    try:
        result = inspect_file(args.file, args.kind)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result['rejected']))


if __name__ == '__main__':
    raise SystemExit(main())
