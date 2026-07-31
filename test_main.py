import pytest
from fastapi.testclient import TestClient
from main import app, tasks  # Import the application and the tasks list


# ==========================================
#              1. FIXTURES
# ==========================================

@pytest.fixture
def api_client():
    """Creates an isolated web client to send HTTP requests."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_tasks():
    """Clears the tasks list before each test to ensure test isolation."""
    tasks.clear()
    yield
    tasks.clear()


@pytest.fixture
def valid_task_payload():
    """Returns a valid payload to create a new task."""
    return {"id": 3, "title": "New Task", "completed": False}


@pytest.fixture
def duplicate_task_payload():
    """Returns a task payload with ID=1 to test duplicate ID handling."""
    return {"id": 1, "title": "Duplicate", "completed": False}


# ==========================================
#               2. TESTS
# ==========================================

def test_read_tasks(api_client):
    """Tests retrieving the list of all tasks."""
    # Populate the in-memory database before asserting
    api_client.post("/tasks", json={"id": 1, "title": "Task 1", "completed": False})
    api_client.post("/tasks", json={"id": 2, "title": "Task 2", "completed": True})

    response = api_client.get("/tasks")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_add_task(api_client, valid_task_payload):
    """Tests successful creation of a new task."""
    response = api_client.post("/tasks", json=valid_task_payload)
    assert response.status_code == 200
    assert response.json()["title"] == valid_task_payload["title"]

    # Verify that the task is actually accessible by its ID
    get_response = api_client.get(f"/tasks/{valid_task_payload['id']}")
    assert get_response.status_code == 200


def test_delete_task(api_client):
    """Tests deleting an existing task."""
    # Create a task to be deleted
    api_client.post("/tasks", json={"id": 1, "title": "Task to delete", "completed": False})

    response = api_client.delete("/tasks/1")
    assert response.status_code == 200

    # Verify the side effect: the task should no longer exist
    get_response = api_client.get("/tasks/1")
    assert get_response.status_code == 404


def test_update_task(api_client):
    """Tests updating task details."""
    # Create a task to be updated
    api_client.post("/tasks", json={"id": 1, "title": "Old Task", "completed": False})

    payload = {"id": 1, "title": "Updated Task", "completed": True}
    response = api_client.put("/tasks/1", json=payload)
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Task"
    assert response.json()["completed"] is True


def test_search_tasks(api_client):
    """Tests successful search by keyword."""
    api_client.post("/tasks", json={"id": 1, "title": "Implement layout", "completed": False})

    response = api_client.get("/tasks/search/?query=layout")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == "Implement layout"


def test_get_stats(api_client):
    """Tests calculating aggregated task statistics."""
    api_client.post("/tasks", json={"id": 1, "title": "Task 1", "completed": True})
    api_client.post("/tasks", json={"id": 2, "title": "Task 2", "completed": False})

    response = api_client.get("/tasks/stats/")
    assert response.status_code == 200
    data = response.json()
    assert data["total_tasks"] == 2
    assert data["completed_tasks"] == 1
    assert data["percentage"] == 50.0


def test_add_duplicate_task(api_client, duplicate_task_payload):
    """Tests error handling when creating a task with an already existing ID."""
    # Create the original task with ID=1
    api_client.post("/tasks", json={"id": 1, "title": "Original Task", "completed": False})

    # Try to submit a duplicate task with ID=1
    response = api_client.post("/tasks", json=duplicate_task_payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Task with this ID already exists"


def test_search_tasks_not_found(api_client):
    """Tests that an empty list is returned when no search matches are found."""
    response = api_client.get("/tasks/search/?query=aliens")
    assert response.status_code == 200
    assert response.json() == []


def test_delete_completed_tasks(api_client):
    """Tests bulk deletion of all completed tasks."""
    api_client.post("/tasks", json={"id": 1, "title": "Task 1", "completed": True})
    api_client.post("/tasks", json={"id": 2, "title": "Task 2", "completed": False})

    response = api_client.delete("/tasks/completed/")
    assert response.status_code == 200

    # Verify that the completed task is deleted, and the incomplete one remains
    remaining_tasks = api_client.get("/tasks").json()
    for task in remaining_tasks:
        assert task["completed"] is False


def test_add_task_invalid_data(api_client):
    """Tests FastAPI validation error when submitting invalid data (missing title)."""
    response = api_client.post("/tasks", json={"id": 4})
    assert response.status_code == 422


def test_delete_nonexistent_task(api_client):
    """Tests error handling when deleting a non-existent task."""
    response = api_client.delete("/tasks/99999")
    assert response.status_code == 404


def test_update_nonexistent_task(api_client):
    """Tests error handling when trying to update a non-existent task."""
    payload = {"id": 999, "title": "Non-existent", "completed": True}
    response = api_client.put("/tasks/999", json=payload)
    assert response.status_code == 404
    assert response.json()["detail"] == "Task not found"
