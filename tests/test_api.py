"""Интеграционные тесты маршрутов и матрицы прав трех ролей."""
import json
import secrets


def test_login_negative(server):
    assert server.post("/login",json={"login":"admin","password":"wrong"}).status_code==401
    assert server.get("/catalog").status_code==401
    assert server.get("/catalog",headers={"Authorization":"Bearer invalid"}).status_code==401


def test_catalog_filter_and_sort(server,viewer):
    unfiltered=server.get("/catalog?size=25",headers=viewer).json
    assert len(unfiltered["rows"])==25
    assert unfiltered["total"]>=880
    data=server.get("/catalog",query_string={"q":"ПСИХОЛОГ","sort":"price","min_price":1000},headers=viewer).json
    assert data["rows"]
    assert all("психолог" in r["title"].casefold() or "психолог" in r["school"].casefold() for r in data["rows"])
    prices=[r["total"] for r in data["rows"]]
    assert prices==sorted(prices)
    next_page=server.get("/catalog?page=2&size=25",headers=viewer).json
    assert not set(r["id"] for r in next_page["rows"])&set(r["id"] for r in unfiltered["rows"])


def test_access_matrix(server,viewer,analyst,admin):
    assert server.get("/users",headers=viewer).status_code==403
    assert server.get("/users",headers=analyst).status_code==403
    assert server.get("/users",headers=admin).status_code==200
    assert server.get("/imports",headers=viewer).status_code==403
    assert server.get("/imports",headers=analyst).status_code==200
    assert server.post("/models/train",headers=viewer,json={}).status_code==403
    assert server.delete("/courses/1",headers=viewer).status_code==403


def test_market_and_details(server,viewer):
    data=server.get("/dashboard",headers=viewer).json
    assert data["courses"]==887
    assert data["schools"]>=20
    assert data["median"]>0
    assert len(data["trend"])>=20
    row=server.get(f"/courses/{data['changes'][0]['id']}",headers=viewer).json
    assert row["page"].startswith("https://")
    assert len(row["history"])>=2
    assert server.get("/courses/999999",headers=viewer).status_code==404


def test_prediction_validation_and_persistence(server,viewer,admin):
    payload={"features":{"school":"Skillbox","category":"Python-разработка","duration_months":9,
                         "document_type":"Сертификат","guarantee_type":"Нет"}}
    response=server.post("/predict",headers=viewer,json=payload)
    assert response.status_code==200,response.json
    value=response.json
    assert 0<=value["lower"]<=value["estimate"]<=value["upper"]
    assert value["estimate"]>0
    assert any(r["id"]==value["id"] for r in server.get("/predictions",headers=viewer).json)
    assert not any(r["id"]==value["id"] for r in server.get("/predictions",headers=admin).json)
    payload["features"]["duration_months"]=999
    assert server.post("/predict",headers=viewer,json=payload).status_code==400


def test_forecast(server,viewer):
    data=server.get("/dashboard",headers=viewer).json
    course=next(x for x in data["changes"] if len(server.get(f"/courses/{x['id']}",headers=viewer).json["history"])>=7)
    response=server.post("/forecast",headers=viewer,json={"course_id":course["id"],"horizon":7})
    assert response.status_code==200,response.json
    result=response.json
    assert len(result["points"])==7
    assert result["points"][0]["date"]>result["last_date"]
    assert min(result["backtest"],key=lambda x:result["backtest"][x]["mae"])==result["method"]
    assert server.post("/forecast",headers=viewer,json={"course_id":course["id"],"horizon":30}).status_code==400
    assert server.get("/time-forecasts",headers=viewer).json


def test_import_and_duplicate(server,analyst):
    content="id,school,course,direction,course_total_rub,checked,page\nfixture-001,Test school,Test course,Test category,10000,2026-12-03,https://example.org/course\nfixture-002,Test school,Test course2,Test category,-15,2026-12-03,https://example.org/course2"
    data={"kind":"catalog","content":content,"file_name":"fixture.csv","source_name":"Тест",
          "source_url":"https://example.org/","license":"Тест"}
    preview=server.post("/import/preview",headers=analyst,json=data).json
    assert preview["valid"]==preview["rejected"]==1
    for _ in range(2):
        result=server.post("/import/apply",headers=analyst,json=data)
        assert result.json["accepted"]==1
    rows=server.get("/catalog",headers=analyst,query_string={"q":"Test course"}).json
    assert rows["total"]==1
    detail=server.get(f"/courses/{rows['rows'][0]['id']}",headers=analyst).json
    assert len(detail["history"])==1


def test_create_edit_archive(server,analyst):
    payload={"course":"Контрольный курс","school":"Контрольная школа","direction":"Тест",
             "course_total_rub":"23000","checked":"2026-12-03","page":"https://example.org/test",
             "duration":"5 месяцев"}
    result=server.post("/courses",headers=analyst,json=payload)
    assert result.status_code==200,result.json
    course_id=result.json["id"]
    payload.update(course_total_rub="25000",checked="2026-12-04")
    assert server.put(f"/courses/{course_id}",headers=analyst,json=payload).status_code==200
    detail=server.get(f"/courses/{course_id}",headers=analyst).json
    assert detail["total"]==25000
    assert len(detail["history"])==2
    assert server.delete(f"/courses/{course_id}",headers=analyst).status_code==200
    assert server.get(f"/courses/{course_id}",headers=analyst).json["active"]==0


def test_comparison_settings_and_report_log(server,viewer):
    assert server.post("/comparisons",headers=viewer,json={"title":"Test","ids":[1]}).status_code==400
    assert server.post("/comparisons",headers=viewer,json={"title":"Test","ids":[1,2]}).status_code==200
    saved=server.get("/comparisons",headers=viewer).json
    assert json.loads(saved[0]["course_ids"])==[1,2]
    assert server.delete(f"/comparisons/{saved[0]['id']}",headers=viewer).status_code==200
    assert server.put("/settings",headers=viewer,json={"theme":"dark","page_size":"25"}).status_code==200
    assert server.get("/settings",headers=viewer).json["theme"]=="dark"
    assert server.put("/settings",headers=viewer,json={"theme":"unknown"}).status_code==400
    assert server.post("/report-log",headers=viewer,json={"file_name":"test.xlsx","type":"Каталог"}).status_code==200
    assert server.get("/report-log",headers=viewer).json[0]["file_name"]=="test.xlsx"


def test_admin_create_edit_and_login(server,admin):
    temporary=secrets.token_urlsafe(18)
    user={"login":"tester","display_name":"Тестовый пользователь","role":"viewer","active":True,"password":temporary}
    assert server.post("/users",headers=admin,json=user).status_code==200
    rows=server.get("/users",headers=admin).json
    target=next(r for r in rows if r["login"]=="tester")
    assert "password_hash" not in target
    assert server.post("/login",json={"login":"tester","password":temporary}).status_code==200
    user.update(active=False,password="")
    assert server.put(f"/users/{target['id']}",headers=admin,json=user).status_code==200
    assert server.post("/login",json={"login":"tester","password":temporary}).status_code==401


def test_profile(server,viewer):
    profile=server.get("/profile",headers=viewer).json
    assert profile["role"]=="viewer"
    assert server.post("/profile",headers=viewer,json={"display_name":"Новое имя"}).status_code==200
    assert server.get("/profile",headers=viewer).json["display_name"]=="Новое имя"
    assert server.post("/profile",headers=viewer,json={"display_name":"Имя","new_password":secrets.token_urlsafe(18),"old_password":"bad"}).status_code==400


def test_retrain_models(server,analyst):
    previous=server.get("/models",headers=analyst).json["run"]["id"]
    response=server.post("/models/train",headers=analyst,json={"seed":42})
    assert response.status_code==200,response.json
    data=response.json
    assert data["run"]["id"]>previous
    assert len(data["scores"])==4
    assert data["run"]["train_count"]+data["run"]["test_count"]==data["run"]["sample_count"]
    assert server.get("/models",headers=analyst).json["run"]["id"]==data["run"]["id"]

