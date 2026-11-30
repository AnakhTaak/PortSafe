from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
API = "/api/v1"


def test_health_identifies_simulation() -> None:
    response = client.get(f"{API}/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "mode": "simulation",
        "simulated": True,
    }


def test_list_ports_returns_simulated_port_models() -> None:
    response = client.get(f"{API}/ports")

    assert response.status_code == 200
    body = response.json()
    assert body["simulated"] is True
    assert len(body["data"]) == 3
    assert body["data"][0] == {
        "id": "halifax",
        "name": "Halifax Harbour",
        "region": "Nova Scotia, Canada",
        "position": [-63.57, 44.65],
        "zoom": 11.6,
    }


def test_get_port_returns_single_record() -> None:
    response = client.get(f"{API}/ports/halifax")

    assert response.status_code == 200
    assert response.json()["data"]["id"] == "halifax"
    assert response.json()["simulated"] is True


def test_get_port_returns_not_found_for_unknown_identifier() -> None:
    response = client.get(f"{API}/ports/not-a-port")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["simulated"] is True


def test_invalid_identifier_format_is_validated() -> None:
    response = client.get(f"{API}/vessels/invalid%20id")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_vessels_supports_port_filter_and_fictional_record() -> None:
    response = client.get(f"{API}/vessels", params={"port_id": "vancouver"})

    assert response.status_code == 200
    body = response.json()
    assert body["simulated"] is True
    assert body["data"] == [
        {
            "id": "ps-1430",
            "name": "Pacific Linden",
            "type": "Cargo",
            "position": [-123.105, 49.304],
            "heading": 144.0,
            "speedKnots": 7.3,
            "destination": "Vancouver",
            "estimatedArrival": "16:50 PST",
            "status": "Under way",
            "portId": "vancouver",
        }
    ]


def test_get_vessel_returns_single_fictional_record() -> None:
    response = client.get(f"{API}/vessels/ps-1042")

    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Northstar Meridian"
    assert response.json()["simulated"] is True


def test_get_vessel_returns_not_found_for_unknown_identifier() -> None:
    response = client.get(f"{API}/vessels/ps-9999")

    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "not_found",
        "message": "Vessel 'ps-9999' was not found",
    }


def test_invalid_query_parameters_return_validation_error() -> None:
    response = client.get(f"{API}/vessels", params={"limit": 0})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_invalid_port_filter_returns_validation_error() -> None:
    response = client.get(f"{API}/vessels", params={"port_id": "bad id"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_unmatched_route_uses_consistent_error_envelope() -> None:
    response = client.get(f"{API}/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["simulated"] is True


def test_statistics_response_is_typed_and_simulated() -> None:
    response = client.get(f"{API}/statistics", params={"port_id": "halifax"})

    assert response.status_code == 200
    assert response.json() == {
        "data": {
            "portId": "halifax",
            "activeVessels": 24,
            "arrivalsToday": 18,
            "departuresToday": 12,
            "averageTurnaroundHours": 31.6,
            "simulated": True,
        },
        "simulated": True,
    }


def test_statistics_for_unknown_port_returns_not_found() -> None:
    response = client.get(f"{API}/statistics", params={"port_id": "unknown-port"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_status_endpoint_reports_operational_mock_mode() -> None:
    response = client.get(f"{API}/status")

    assert response.status_code == 200
    assert response.json() == {
        "status": "operational",
        "mode": "simulation",
        "dataSource": "mock",
        "simulated": True,
    }
