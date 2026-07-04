from fastapi.testclient import TestClient
from main import app

client = TestClient(app)
payload = {
    'email': 'testuser@example.com',
    'password': 'TestPass123!',
    'confirm_password': 'TestPass123!',
    'first_name': 'Test',
    'last_name': 'User',
    'phone_number': '+1234567890',
    'country': 'India',
    'state': 'MH',
    'city': 'Mumbai',
    'accept_terms': True,
    'accept_privacy': True,
}
r = client.post('/auth/register', json=payload)
print(r.status_code)
print(r.text)
