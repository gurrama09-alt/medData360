import json
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_and_dashboard():
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "ok"

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["database_mode"] in {"supabase", "local_memory"}

    d = client.get("/api/dashboard/stats")
    assert d.status_code == 200
    assert "total_datasets_processed" in d.json()


def test_module1_privacy_and_fhir():
    # Load 20 synthetic patients
    r = client.post("/api/privacy/load-sample")
    assert r.status_code == 200
    data = r.json()
    assert data["row_count"] == 20
    ds_id = data["dataset_id"]

    # Assess risk
    risk = client.post("/api/privacy/risk", json={"dataset_id": ds_id})
    assert risk.status_code == 200
    assert risk.json()["record_count"] == 20

    # Anonymise with k=3
    anon = client.post(
        "/api/privacy/anonymise",
        json={"dataset_id": ds_id, "k_value": 3, "l_value": 2, "t_threshold": 0.5, "suppress_outliers": True},
    )
    assert anon.status_code == 200
    ares = anon.json()
    assert "name" in ares["removed_columns"]
    assert ares["verification"]["k_satisfied"] is True
    assert ares["verification"]["actual_min_k"] >= 3

    # Exports
    assert client.get(f"/api/privacy/export/{ds_id}/csv").status_code == 200
    assert client.get(f"/api/privacy/export/{ds_id}/json").status_code == 200
    assert client.get(f"/api/privacy/export/{ds_id}/report").status_code == 200
    assert client.get(f"/api/privacy/export/{ds_id}/comparison").status_code == 200

    # Direct patient details submission
    direct = client.post(
        "/api/privacy/submit-records",
        json={
            "records": [
                {
                    "name": "Test Patient",
                    "age": 42,
                    "gender": "Female",
                    "zip_code": "10001",
                    "diagnosis": "Asthma",
                }
            ]
        },
    )
    assert direct.status_code == 200
    d_id = direct.json()["dataset_id"]
    d_anon = client.post(
        "/api/privacy/anonymise",
        json={"dataset_id": d_id, "k_value": 3, "suppress_outliers": False},
    )
    assert d_anon.status_code == 200
    assert d_anon.json()["utility"]["records_retained"] == 1
    assert client.get(f"/api/privacy/export/{d_id}/csv").status_code == 200
    assert client.get(f"/api/privacy/export/{d_id}/json").status_code == 200

    # FHIR JSON upload
    fhir_bundle = {
        "resourceType": "Bundle",
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "p1",
                    "name": [{"text": "Jane Doe"}],
                    "birthDate": "1985-04-01",
                    "gender": "female",
                    "address": [{"postalCode": "10001"}],
                }
            }
        ],
    }
    up = client.post(
        "/api/privacy/upload",
        files={"file": ("fhir.json", json.dumps(fhir_bundle).encode("utf-8"), "application/json")},
    )
    assert up.status_code == 200
    assert up.json()["format"] == "fhir_json"


def test_module2_clinical_interpretation():
    r = client.post(
        "/api/clinical/analyze",
        json={"text": "Patient reports fever and headache but denies chest pain."},
    )
    assert r.status_code == 200
    res = r.json()
    assertions = {e["text"].lower(): e["assertion"] for e in res["entities"]}
    assert assertions["fever"] == "Present"
    assert assertions["headache"] == "Present"
    assert assertions["chest pain"] == "Absent"
    assert res["structured_form"]["patient_age"] == "Not stated"
    assert len(res["explanations"]["confirmed_diagnoses"]) == 0
    assert len(res["explanations"]["missing_information"]) > 0

    # Test symptom pattern -> possible explanation without fabricating confirmed diagnosis
    r2 = client.post(
        "/api/clinical/analyze",
        json={"text": "Patient presents with fever and productive cough."},
    )
    assert r2.status_code == 200
    res2 = r2.json()
    assert len(res2["explanations"]["confirmed_diagnoses"]) == 0
    assert any("Respiratory" in p["explanation"] for p in res2["explanations"]["possible_explanations"])

    sim = client.post("/api/clinical/similar-cases", json={"query": "fever cough chest pain", "top_k": 3})
    assert sim.status_code == 200
    assert len(sim.json()["results"]) == 3


def test_module3_integration_and_reports():
    client.delete("/api/integration/clear")
    r = client.post("/api/integration/load-sample")
    assert r.status_code == 200
    data = r.json()
    assert data["added_count"] == 7
    assert data["readiness"]["total_duplicate_images"] >= 2

    std = client.post(
        "/api/integration/standardise",
        json={"target_width": 224, "target_height": 224, "target_format": "PNG", "convert_to_rgb": True},
    )
    assert std.status_code == 200
    assert std.json()["standardised_count"] == 7

    split = client.post(
        "/api/integration/split",
        json={"train_ratio": 0.7, "val_ratio": 0.15, "test_ratio": 0.15, "seed": 42},
    )
    assert split.status_code == 200
    assert split.json()["split"]["leakage_detected"] is False

    # Unified reports (JSON, CSV, PDF)
    rep = client.get("/api/reports/unified")
    assert rep.status_code == 200
    csv_rep = client.get("/api/reports/unified/csv")
    assert csv_rep.status_code == 200
    pdf_rep = client.get("/api/reports/unified/pdf")
    assert pdf_rep.status_code == 200
    assert pdf_rep.content[:4] == b"%PDF"
