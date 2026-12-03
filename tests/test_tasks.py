import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base, get_db
from app.main import app

test_engine = create_engine(
    "sqlite:///./test_tasks.db", connect_args={"check_same_thread": False}
)
Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = Session(test_engine)
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
# 1. Wraps our fastAPI in the TestClient
client = TestClient(app)


def auth_header(name: str, email: str, password: str = "secret123") -> dict[str, str]:
    registered = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert registered.status_code == 201, registered.text
    token_response = client.post(
        "/auth/token",
        data={"username": email, "password": password},
    )
    assert token_response.status_code == 200, token_response.text
    token = token_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# 2. Auto-reset the in-memory store before EVERY test
@pytest.fixture(autouse=True)
def empty_store():
    """Reset the in-memory store before and after every single test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def asha_headers():
    return auth_header("Asha", "asha@example.com")


@pytest.fixture
def sample_task(asha_headers):
    response = client.post(
        "/tasks",
        headers=asha_headers,
        json={
            "title": "To do",
            "description": "Run morning errands.",
            "status": "todo",
            "priority": "low",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


# Create
def test_create_task(asha_headers):
    response = client.post(
        "/tasks",
        headers=asha_headers,
        json={
            "title": "Write tests",
            "description": "Cover all endpoints",
            "status": "in_progress",
            "priority": "high",
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["title"] == "Write tests"
    assert data["status"] == "in_progress"
    assert data["priority"] == "high"
    assert "created_at" in data


def test_create_duplicate_titel_returns_409(asha_headers, sample_task):
    response = client.post(
        "/tasks",
        headers=asha_headers,
        json={
            "title": "to do",
            "description": "Duplicate attempt",
            "status": "todo",
            "priority": "medium",
        },
    )
    assert response.status_code == 409


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"title": "ab", "status": "todo", "priority": "low", "user_id": 1},
        {"title": "Valid", "status": "invalid", "priority": "low", "user_id": 2},
        {"title": "Valid", "status": "todo", "priority": "urgent", "user_id": 1},
        {"status": "todo", "priority": "low"},
    ],
)
def test_create_task_validation_422(asha_headers, invalid_payload):
    response = client.post("/tasks", headers=asha_headers, json=invalid_payload)
    assert response.status_code == 422


# Read


def test_get_all_tasks_and_filters(asha_headers):
    client.post(
        "/tasks",
        headers=asha_headers,
        json={
            "title": "Buy milk",
            "description": "Have a milk.",
            "status": "todo",
            "priority": "low",
        },
    )
    client.post(
        "/tasks",
        headers=asha_headers,
        json={
            "title": "Deploy API",
            "description": "Have a good API",
            "status": "done",
            "priority": "high",
        },
    )

    all_res = client.get("/tasks", headers=asha_headers)
    assert all_res.status_code == 200
    assert len(all_res.json()) == 2

    filtered = client.get(
        "/tasks", headers=asha_headers, params={"status": "done", "priority": "high"}
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["title"] == "Deploy API"


def test_get_single_task_success(sample_task, asha_headers):
    response = client.get(f"/tasks/{sample_task['id']}", headers=asha_headers)
    assert response.status_code == 200
    assert response.json()["title"] == "To do"


def test_get_missing_task_return_404(asha_headers):
    response = client.get("/tasks/99", headers=asha_headers)
    assert response.status_code == 404


# Update
def test_put_replaces_entire_task(sample_task, asha_headers):
    response = client.put(
        f"/tasks/{sample_task['id']}",
        headers=asha_headers,
        json={
            "title": "Replaced Title",
            "description": "Brand new description",
            "status": "done",
            "priority": "high",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["title"] == "Replaced Title"
    assert data["status"] == "done"
    assert data["priority"] == "high"


def test_patch_update_partial_fields(sample_task, asha_headers):
    response = client.patch(
        f"/tasks/{sample_task['id']}",
        headers=asha_headers,
        json={"status": "done"},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "done"
    assert data["title"] == "To do"


def test_patch_empty_body_returns_422(sample_task, asha_headers):
    response = client.patch(
        f"/tasks/{sample_task['id']}", headers=asha_headers, json={}
    )
    assert response.status_code == 422


# Delete
def test_delete_task_success(sample_task, asha_headers):
    del_res = client.delete(f"/tasks/{sample_task['id']}", headers=asha_headers)
    assert del_res.status_code == 204
    assert del_res.text == ""

    get_res = client.get(f"/tasks/{sample_task['id']}", headers=asha_headers)
    assert get_res.status_code == 404


def test_delete_missing_task_return_404(asha_headers):
    response = client.delete("/tasks/99", headers=asha_headers)
    assert response.status_code == 404


# 4. Test 2: Fetching an existing task returns 200 and same data
def test_get_existing_task(asha_headers):
    create_response = client.post(
        "/tasks",
        headers=asha_headers,
        json={
            "title": "To do",
            "description": "Run",
            "status": "todo",
            "priority": "low",
        },
    )
    task_id = create_response.json()["id"]

    get_response = client.get(f"/tasks/{task_id}", headers=asha_headers)
    assert get_response.status_code == 200
    assert get_response.json()["id"] == task_id
    assert get_response.json()["title"] == "To do"


# 5. Test 3: Fetching a non-existent task return 404
def test_get_missing_task(asha_headers):
    response = client.get("/tasks/99", headers=asha_headers)
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found."}


def test_task_requires_login():
    response = client.post(
        "/tasks",
        json={
            "title": "To do",
            "description": "Cover all endpoints",
            "status": "todo",
            "priority": "low",
        },
    )
    assert response.status_code == 401


def test_other_user_cannot_see_task(asha_headers, sample_task):
    ravi_headers = auth_header("Ravi", "ravi@example.com")

    listed = client.get("/tasks", headers=ravi_headers)
    assert listed.status_code == 200
    assert listed.json() == []

    fetched = client.get(f"/tasks/{sample_task['id']}", headers=ravi_headers)
    assert fetched.status_code == 404
    assert fetched.json() == {"detail": "Task not found."}
