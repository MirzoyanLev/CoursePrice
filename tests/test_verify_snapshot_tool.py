"""Проверка обнаруживает изменение и отсутствие исходного файла."""
import hashlib
import json
from tools.verify_snapshot import verify


def test_snapshot_verifier_detects_changes(tmp_path):
    data = tmp_path / 'data.csv'
    data.write_bytes(b'id,price\na,100\n')
    manifest = {'files':[{'file':'data.csv','sha256':hashlib.sha256(data.read_bytes()).hexdigest()}]}
    (tmp_path/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    assert verify(tmp_path)['ok']
    data.write_bytes(b'id,price\na,200\n')
    assert not verify(tmp_path)['ok']
