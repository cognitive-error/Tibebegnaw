from app import create_app


def test_homepage_returns_success():
    app = create_app()
    app.config.update(TESTING=True)

    with app.test_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert b"ScholarAI" in response.data
    assert b"Test your research idea before you begin" in response.data
    assert b'id="research-form"' in response.data
    assert b"Supporting evidence" in response.data
