from fastapi.testclient import TestClient


def authenticate_client(client: TestClient, role: str = "ANALYST") -> dict:
    """Authenticates an existing TestClient via the academic demo session endpoint."""
    res = client.post(f"/api/v1/auth/demo-session?role={role}")
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    client.headers.update(headers)
    return headers
