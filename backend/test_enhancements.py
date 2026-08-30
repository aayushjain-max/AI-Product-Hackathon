from fastapi.testclient import TestClient
from app.main import app
from app.seed import seed_database_if_needed

seed_database_if_needed()
client = TestClient(app)

# 1. Test Login
res = client.post('/api/auth/login', data={'username': 'alex.mercer@apexcloud.io', 'password': 'admin123'})
assert res.status_code == 200, f'Login failed: {res.text}'
token = res.json()['access_token']
headers = {'Authorization': f'Bearer {token}'}
print('[PASS] Login successful')

# 2. Test Get Prospects
res = client.get('/api/prospects', headers=headers)
assert res.status_code == 200, f'Get prospects failed: {res.text}'
prospects = res.json()['items']
assert len(prospects) >= 6, f'Expected at least 6 prospects, got {len(prospects)}'
p1 = prospects[0]
print(f"[PASS] Retrieved {len(prospects)} prospects. P1 Next Action: {p1.get('next_action')}")

# 3. Test Activity Timeline
res = client.get(f"/api/prospects/{p1['id']}/activities", headers=headers)
assert res.status_code == 200
acts = res.json()
print(f"[PASS] Retrieved {len(acts)} timeline activities for prospect {p1['id']}")

# 4. Test Create Activity (Call outcome)
new_act_res = client.post(f"/api/prospects/{p1['id']}/activities", headers=headers, json={
    'type': 'call',
    'title': 'Call with Elena Rostova',
    'description': 'Connected · Confirmed legal review timeline for Tuesday.',
    'source': 'manual',
    'status': 'completed',
    'activity_metadata': '{"outcome": "connected", "duration": "15 min"}'
})
assert new_act_res.status_code == 201, f'Create activity failed: {new_act_res.text}'
print('[PASS] Successfully logged call activity with outcome')

# 5. Test Notes
res = client.get(f"/api/prospects/{p1['id']}/notes", headers=headers)
assert res.status_code == 200
notes = res.json()
print(f"[PASS] Retrieved {len(notes)} notes")

new_note_res = client.post(f"/api/prospects/{p1['id']}/notes", headers=headers, json={
    'title': 'Automated Test Note',
    'content': 'Enterprise security questionnaire reviewed and approved.'
})
assert new_note_res.status_code == 201
note_id = new_note_res.json()['id']
print(f'[PASS] Created note {note_id}')

# 6. Test Related Records
res = client.get(f"/api/prospects/{p1['id']}/related", headers=headers)
assert res.status_code == 200
related = res.json()
assert 'company' in related and 'contacts' in related and 'deals' in related and 'meetings' in related
print(f"[PASS] Related records retrieved: Company={related['company']['name']}, Contacts={len(related['contacts'])}, Deals={len(related['deals'])}, Meetings={len(related['meetings'])}")

# 7. Test Reminder / Snooze
res = client.post(f"/api/prospects/{p1['id']}/reminder", headers=headers, json={
    'title': 'Follow up on MSA contract signing',
    'remind_at': '2026-09-01T10:00:00',
    'description': 'Check with procurement director',
    'status': 'snoozed'
})
assert res.status_code == 201
print('[PASS] Set reminder / snooze successfully')

# 8. Test Update Next Action
res = client.patch(f"/api/prospects/{p1['id']}", headers=headers, json={
    'next_action': 'Finalize enterprise signoff and schedule live kickoff',
    'next_action_priority': 'critical',
    'next_action_due': '2026-09-02T11:00:00',
    'next_action_source': 'manual'
})
assert res.status_code == 200
assert res.json()['next_action'] == 'Finalize enterprise signoff and schedule live kickoff'
print('[PASS] Next action updated and verified')

print('ALL BACKEND VERIFICATION TESTS PASSED SUCCESSFULLY!')
