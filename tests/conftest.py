import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from courseprice.config import initialize_workspace,read_initial_credentials
from courseprice.server import create_app


@pytest.fixture(scope="module")
def environment(tmp_path_factory):
    root = tmp_path_factory.mktemp("courseprice")
    return initialize_workspace(root)


@pytest.fixture(scope="module")
def server(environment):
    return create_app(*environment).test_client()


def login(server, role, environment):
    password = read_initial_credentials(environment[0].parent)[role]
    reply = server.post("/login",json={"login":role,"password":password})
    assert reply.status_code == 200
    return {"Authorization":"Bearer "+reply.json["token"]}


@pytest.fixture(scope="module")
def admin(server,environment):
    return login(server,"admin",environment)


@pytest.fixture(scope="module")
def analyst(server,environment):
    return login(server,"analyst",environment)


@pytest.fixture(scope="module")
def viewer(server,environment):
    return login(server,"viewer",environment)

