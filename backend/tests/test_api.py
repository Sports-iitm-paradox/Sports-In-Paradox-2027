import os
if os.path.exists('test_sports_paradox.db'):
    os.remove('test_sports_paradox.db')
os.environ["DATABASE_URL"] = "sqlite:///./test_sports_paradox.db"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-tests"
os.environ["SEED_DEMO"] = "false"

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from app.main import app, DEFAULT_PERMISSIONS
from app.database import Base, SessionLocal, engine
from app.schema import initialize_schema
from app import models
from app.security import hash_password
import json

# All sample records are test fixtures only. The application itself never seeds
# events, sports, users, schedules, results or announcements.
initialize_schema()
with SessionLocal() as db:
    assert db.scalar(select(func.count()).select_from(models.User)) == 0
    assert db.scalar(select(func.count()).select_from(models.Event)) == 0
    test_users = [
        models.User(name="Test Core", email="core@sports.paradox", password_hash=hash_password("ParadoxCore2027!"), department_role="CORE"),
        models.User(name="Test Deputy", email="deputy@sports.paradox", password_hash=hash_password("ParadoxDeputy2027!"), department_role="DEPUTY_CORE"),
        models.User(name="Test Super Coordinator", email="super@sports.paradox", password_hash=hash_password("ParadoxSuper2027!"), department_role="SUPER_COORDINATOR"),
        models.User(name="Test Coordinator", email="coordinator@sports.paradox", password_hash=hash_password("ParadoxCoord2027!"), department_role="COORDINATOR"),
        models.User(name="Test Department Volunteer", email="volunteer@sports.paradox", password_hash=hash_password("ParadoxVolunteer2027!"), department_role="VOLUNTEER"),
        models.User(name="Test Event Head", email="cricket.head@sports.paradox", password_hash=hash_password("CricketHead2027!")),
        models.User(name="Test Event Deputy", email="cricket.deputy@sports.paradox", password_hash=hash_password("CricketDeputy2027!")),
        models.User(name="Test Event Volunteer", email="cricket.volunteer@sports.paradox", password_hash=hash_password("CricketVolunteer2027!")),
    ]
    db.add_all(test_users)
    db.flush()
    test_events = [
        models.Event(slug="cricket", name="Cricket", category="PHYSICAL_SPORT", sport_type="Cricket", competition_mode="INTER_HOUSE", tagline="Test fixture", description="Test-only event", published=True, status="PUBLISHED", page_config=json.dumps({"modules":["OVERVIEW","SCHEDULE","RESULTS","POINTS_TABLE"]}), scoring_config=json.dumps({"points_per_win":3,"points_per_draw":1})),
        models.Event(slug="football", name="Football", category="PHYSICAL_SPORT", sport_type="Football", competition_mode="INTER_HOUSE", published=True, status="PUBLISHED", page_config=json.dumps({"modules":["OVERVIEW","SCHEDULE","RESULTS"]}), scoring_config="{}"),
        models.Event(slug="badminton", name="Badminton", category="PHYSICAL_SPORT", sport_type="Badminton", published=True, status="PUBLISHED", page_config="{}", scoring_config="{}"),
        models.Event(slug="volleyball", name="Volleyball", category="PHYSICAL_SPORT", sport_type="Volleyball", published=True, status="PUBLISHED", page_config="{}", scoring_config="{}"),
        models.Event(slug="basketball", name="Basketball", category="PHYSICAL_SPORT", sport_type="Basketball", published=True, status="PUBLISHED", page_config="{}", scoring_config="{}"),
        models.Event(slug="chess", name="Chess", category="CHESS", sport_type="Chess", published=True, status="PUBLISHED", page_config="{}", scoring_config="{}"),
        models.Event(slug="kampus-run", name="Kampus Run", category="ATHLETICS", sport_type="Road Running", published=True, status="PUBLISHED", page_config="{}", scoring_config="{}"),
        models.Event(slug="athletics", name="Athletics", category="ATHLETICS", sport_type="Athletics", published=True, status="PUBLISHED", page_config="{}", scoring_config="{}"),
    ]
    db.add_all(test_events)
    db.flush()
    core, deputy, super_coord, coordinator, volunteer, event_head, event_deputy, event_volunteer = test_users
    cricket, football, *_rest, kampus_run, athletics = test_events
    assignments = [
        (super_coord, cricket, "SUPER_COORDINATOR"),
        (coordinator, cricket, "COORDINATOR"),
        (volunteer, cricket, "VOLUNTEER"),
        (event_head, cricket, "EVENT_HEAD"),
        (event_deputy, cricket, "EVENT_DEPUTY_HEAD"),
        (event_volunteer, cricket, "EVENT_VOLUNTEER"),
    ]
    for user, event, role in assignments:
        db.add(models.EventAssignment(user_id=user.id, event_id=event.id, event_role=role, permissions=json.dumps(DEFAULT_PERMISSIONS[role])))
    db.add_all([
        models.Match(event_id=cricket.id, title="Test opening fixture", round_name="League", participant_a="Sundarbans", participant_b="Saranda", participant_a_house="Sundarbans", participant_b_house="Saranda", venue="Test venue", status="UPCOMING"),
        models.Match(event_id=cricket.id, title="Test second fixture", round_name="League", participant_a="Nilgiri", participant_b="Nallamala", participant_a_house="Nilgiri", participant_b_house="Nallamala", venue="Test venue", status="UPCOMING"),
    ])
    db.add(models.CustomSection(event_id=cricket.id, title="Test format", section_type="RICH_TEXT", content="Test-only content", sort_order=10, visible=True))
    db.add(models.Announcement(event_id=cricket.id, title="Test announcement", body="Test-only content", priority="NORMAL", published=True, created_by=core.id))
    db.commit()

client = TestClient(app)

def token(email, password):
    response = client.post('/api/auth/login', json={'email': email, 'password': password})
    assert response.status_code == 200, response.text
    return response.json()['access_token']



def test_new_event_is_created_as_unpublished_draft_by_default():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    response = client.post('/api/admin/events', headers={'Authorization': f'Bearer {access}'}, json={
        'name': 'Department-created competition',
        'category': 'PHYSICAL_SPORT',
        'sport_type': 'User-defined sport',
    })
    assert response.status_code == 200, response.text
    event = response.json()
    assert event['published'] is False
    assert event['status'] == 'DRAFT'
    assert client.get('/api/public/events').json()[-1]['name'] != event['name']

def test_public_portal_does_not_require_login():
    response = client.get('/api/public/events')
    assert response.status_code == 200
    assert len(response.json()) >= 8

def test_public_event_has_fixtures_and_announcements():
    response = client.get('/api/public/events/cricket')
    assert response.status_code == 200
    assert response.json()['name'] == 'Cricket'
    assert 'matches' in response.json()
    assert 'announcements' in response.json()


def test_public_match_centre_feed_is_open_and_scoped_to_published_events():
    response = client.get('/api/public/fixtures')
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) >= 2
    assert all(row['event_name'] and row['event_slug'] and row['sport_type'] for row in rows)
    # Public fixture feed must not expose unpublished or draft results.
    assert all(row['result_state'] != 'SUBMITTED' for row in rows)

def test_event_volunteer_is_scoped_to_assigned_event():
    access = token('cricket.volunteer@sports.paradox', 'CricketVolunteer2027!')
    headers = {'Authorization': f'Bearer {access}'}
    cricket = client.get('/api/admin/events/1/matches', headers=headers)
    assert cricket.status_code == 200
    create = client.post('/api/admin/events/1/matches', headers=headers, json={'title':'x','participant_a':'A'})
    assert create.status_code == 403
    football = client.get('/api/admin/events/2/matches', headers=headers)
    assert football.status_code == 403

def test_result_workflow_requires_separate_review_and_publish():
    volunteer = token('cricket.volunteer@sports.paradox', 'CricketVolunteer2027!')
    head = token('cricket.head@sports.paradox', 'CricketHead2027!')
    volunteer_headers = {'Authorization': f'Bearer {volunteer}'}
    head_headers = {'Authorization': f'Bearer {head}'}
    matches = client.get('/api/admin/events/1/matches', headers=volunteer_headers).json()
    match_id = matches[0]['id']
    submitted = client.post(f'/api/admin/matches/{match_id}/submit-result', headers=volunteer_headers,
                             json={'score': {'sundarbans':'120/4','saranda':'98/10'}, 'result_summary':'Sundarbans won by 22 runs', 'winner':'Sundarbans'})
    assert submitted.status_code == 200
    assert submitted.json()['result_state'] == 'SUBMITTED'
    public_match = next(m for m in client.get('/api/public/events/cricket').json()['matches'] if m['id'] == match_id)
    assert public_match['score'] == {}
    assert public_match['winner'] == ''
    private_detail = client.get(f'/api/public/matches/{match_id}')
    assert private_detail.status_code == 200
    assert private_detail.json()['score'] == {}
    # The original submitter cannot approve their own result.
    cannot_self_approve = client.post(f'/api/admin/matches/{match_id}/approve-result', headers=volunteer_headers)
    assert cannot_self_approve.status_code == 403
    approved = client.post(f'/api/admin/matches/{match_id}/approve-result', headers=head_headers)
    assert approved.status_code == 200
    assert approved.json()['result_state'] == 'APPROVED'
    published = client.post(f'/api/admin/matches/{match_id}/publish-result', headers=head_headers)
    assert published.status_code == 200
    public_detail = client.get(f'/api/public/matches/{match_id}')
    assert public_detail.status_code == 200
    assert public_detail.json()['score']['sundarbans'] == '120/4'
    assert public_detail.json()['winner'] == 'Sundarbans'
    assert published.json()['result_state'] == 'PUBLISHED'
    public_match = next(m for m in client.get('/api/public/events/cricket').json()['matches'] if m['id'] == match_id)
    assert public_match['winner'] == 'Sundarbans'
    assert public_match['score']['sundarbans'] == '120/4'

def test_admin_routes_require_login():
    assert client.get('/api/admin/overview').status_code == 401

def test_core_can_manage_events_and_users():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    assert client.get('/api/admin/overview', headers=headers).status_code == 200
    assert client.get('/api/admin/users', headers=headers).status_code == 200

def test_athletics_performance_workflow_and_public_ranking():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    first = client.post('/api/admin/events/7/performances', headers=headers, json={
        'category_name':'3 KM', 'participant_name':'Runner B', 'house_name':'Wayanad',
        'performance_label':'Finish time', 'performance_value': 810, 'performance_unit':'seconds', 'direction':'ASC'
    })
    second = client.post('/api/admin/events/7/performances', headers=headers, json={
        'category_name':'3 KM', 'participant_name':'Runner A', 'house_name':'Namdapha',
        'performance_label':'Finish time', 'performance_value': 790, 'performance_unit':'seconds', 'direction':'ASC'
    })
    assert first.status_code == 200 and second.status_code == 200
    assert client.get('/api/public/events/kampus-run').json()['performances'] == []
    assert client.post(f"/api/admin/performances/{first.json()['id']}/approve", headers=headers).status_code == 200
    assert client.post(f"/api/admin/performances/{first.json()['id']}/publish", headers=headers).status_code == 200
    assert client.post(f"/api/admin/performances/{second.json()['id']}/approve", headers=headers).status_code == 200
    assert client.post(f"/api/admin/performances/{second.json()['id']}/publish", headers=headers).status_code == 200
    public_rows = client.get('/api/public/events/kampus-run').json()['performances']
    assert [r['participant_name'] for r in public_rows] == ['Runner A', 'Runner B']
    assert [r['rank'] for r in public_rows] == [1, 2]

def test_user_can_change_password_and_old_password_stops_working():
    access = token('cricket.volunteer@sports.paradox', 'CricketVolunteer2027!')
    headers = {'Authorization': f'Bearer {access}'}
    changed = client.post('/api/auth/change-password', headers=headers, json={
        'current_password':'CricketVolunteer2027!', 'new_password':'Another-Strong-Password-2027!'
    })
    assert changed.status_code == 200
    assert client.post('/api/auth/login', json={'email':'cricket.volunteer@sports.paradox','password':'CricketVolunteer2027!'}).status_code == 401
    assert client.post('/api/auth/login', json={'email':'cricket.volunteer@sports.paradox','password':'Another-Strong-Password-2027!'}).status_code == 200

def test_non_root_dashboard_activity_is_limited_to_assigned_events():
    from app.database import SessionLocal
    from app import models
    from app.main import log_action

    db = SessionLocal()
    try:
        cricket_event = db.query(models.Event).filter_by(slug='cricket').one()
        football_event = db.query(models.Event).filter_by(slug='football').one()
        actor = db.query(models.User).filter_by(email='cricket.head@sports.paradox').one()
        log_action(db, actor, 'CRICKET_TEST_ACTIVITY', 'TEST', 1, cricket_event.id)
        log_action(db, actor, 'FOOTBALL_PRIVATE_ACTIVITY', 'TEST', 2, football_event.id)
        db.commit()
    finally:
        db.close()

    access = token('cricket.head@sports.paradox', 'CricketHead2027!')
    response = client.get('/api/admin/overview', headers={'Authorization': f'Bearer {access}'})
    assert response.status_code == 200
    visible_event_ids = {event['id'] for event in response.json()['events']}
    activity_event_ids = {entry['event_id'] for entry in response.json()['recent_activity']}
    assert visible_event_ids == {1}
    assert activity_event_ids <= visible_event_ids
    assert all(entry['action'] != 'FOOTBALL_PRIVATE_ACTIVITY' for entry in response.json()['recent_activity'])

def test_only_core_can_appoint_deputy_core():
    deputy = token('deputy@sports.paradox', 'ParadoxDeputy2027!')
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    payload = {
        'name': 'New Deputy Candidate',
        'email': 'new-deputy-candidate@sports.paradox',
        'password': 'A-Strong-Temporary-2027!',
        'department_role': 'DEPUTY_CORE',
    }
    denied = client.post('/api/admin/users', headers={'Authorization': f'Bearer {deputy}'}, json=payload)
    assert denied.status_code == 403
    allowed = client.post('/api/admin/users', headers={'Authorization': f'Bearer {core}'}, json=payload)
    assert allowed.status_code == 200
    assert allowed.json()['department_role'] == 'DEPUTY_CORE'


def test_event_head_cannot_appoint_another_event_head():
    head = token('cricket.head@sports.paradox', 'CricketHead2027!')
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    created = client.post('/api/admin/users', headers={'Authorization': f'Bearer {core}'}, json={
        'name': 'Additional Event Team Member',
        'email': 'additional-event-member@sports.paradox',
        'password': 'A-Strong-Temporary-2027!',
        'department_role': None,
    })
    assert created.status_code == 200
    response = client.post('/api/admin/assignments', headers={'Authorization': f'Bearer {head}'}, json={
        'user_id': created.json()['id'], 'event_id': 1, 'event_role': 'EVENT_HEAD'
    })
    assert response.status_code == 403


def test_event_team_can_mark_a_fixture_live_and_public_feed_reflects_it():
    access = token('cricket.head@sports.paradox', 'CricketHead2027!')
    headers = {'Authorization': f'Bearer {access}'}
    fixtures = client.get('/api/admin/events/1/matches', headers=headers)
    assert fixtures.status_code == 200
    available = next(row for row in fixtures.json() if row['result_state'] != 'PUBLISHED')
    match_id = available['id']

    invalid = client.patch(f'/api/admin/matches/{match_id}', headers=headers, json={'status': 'SUSPENDED'})
    assert invalid.status_code == 422

    updated = client.patch(f'/api/admin/matches/{match_id}', headers=headers, json={'status': 'LIVE'})
    assert updated.status_code == 200
    assert updated.json()['status'] == 'LIVE'

    public = client.get('/api/public/fixtures')
    assert public.status_code == 200
    public_match = next(row for row in public.json() if row['id'] == match_id)
    assert public_match['status'] == 'LIVE'

    reset = client.patch(f'/api/admin/matches/{match_id}', headers=headers, json={'status': 'UPCOMING'})
    assert reset.status_code == 200

    published_fixture = next(row for row in fixtures.json() if row['result_state'] == 'PUBLISHED')
    locked = client.patch(f"/api/admin/matches/{published_fixture['id']}", headers=headers, json={'status': 'LIVE'})
    assert locked.status_code == 409


def test_public_match_detail_is_open_and_does_not_reveal_unpublished_scores():
    response = client.get('/api/public/matches/2')
    assert response.status_code == 200
    payload = response.json()
    assert payload['event_name'] == 'Cricket'
    assert payload['participant_a']
    assert payload['score'] == {}
    assert payload['winner'] == ''

    missing = client.get('/api/public/matches/99999')
    assert missing.status_code == 404

def test_public_houses_list_is_the_official_twelve():
    response = client.get('/api/public/houses')
    assert response.status_code == 200
    assert [row['name'] for row in response.json()] == [
        'Sundarbans', 'Saranda', 'Nilgiri', 'Nallamala', 'Pichavaram', 'Bandipur',
        'Wayanad', 'Namdapha', 'Gir', 'Kaziranga', 'Corbett', 'Kanha'
    ]



def test_group_single_round_robin_uses_configured_houses_and_schedules_each_pair_once():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    created = client.post('/api/admin/events', headers=headers, json={
        'name': 'Group C Fixture Test', 'category': 'PHYSICAL_SPORT',
        'sport_type': 'Football', 'competition_mode': 'INTER_HOUSE',
        'page_config': {'modules': ['OVERVIEW', 'SCHEDULE'], 'house_groups': [
            {'name': 'Group C', 'houses': ['Sundarbans', 'Pichavram', 'Nilgiri', 'Saranda']}
        ]},
    })
    assert created.status_code == 200, created.text
    event_id = created.json()['id']
    generated = client.post(f'/api/admin/events/{event_id}/generate/round-robin', headers=headers, json={
        'group_name': 'Group C', 'venue': 'Main Ground',
        'first_match_at': '2027-01-23T09:00:00+05:30', 'interval_minutes': 60,
    })
    assert generated.status_code == 200, generated.text
    body = generated.json()
    assert body['created'] == 6
    assert body['group_name'] == 'Group C'
    assert all(row['venue'] == 'Main Ground' and row['scheduled_at'] for row in body['matches'])
    pairs = {frozenset((row['participant_a'], row['participant_b'])) for row in body['matches']}
    assert len(pairs) == 6
    assert any('Pichavaram' in pair for pair in pairs)
    assert len({row['scheduled_at'] for row in body['matches']}) == 6

    # A second generation cannot silently overwrite existing draft fixtures.
    blocked = client.post(f'/api/admin/events/{event_id}/generate/round-robin', headers=headers, json={
        'group_name': 'Group C', 'venue': 'Main Ground',
        'first_match_at': '2027-01-23T09:00:00+05:30', 'interval_minutes': 60,
    })
    assert blocked.status_code == 409
    assert blocked.json()['detail']['requires_replace_confirmation'] is True


def test_inter_house_event_requires_two_distinct_official_houses():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    created = client.post('/api/admin/events', headers=headers, json={
        'name': 'House Table Tennis', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Table Tennis',
        'competition_mode': 'INTER_HOUSE', 'published': False,
        'page_config': {'modules': ['OVERVIEW', 'SCHEDULE', 'RESULTS', 'POINTS_TABLE']},
    })
    assert created.status_code == 200, created.text
    event = created.json()
    assert event['competition_mode'] == 'INTER_HOUSE'
    valid = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Opening match', 'participant_a': 'Player A', 'participant_b': 'Player B', 'participant_a_house': 'sundarbans', 'participant_b_house': 'SARANDA'
    })
    assert valid.status_code == 200, valid.text
    assert valid.json()['participant_a'] == 'Sundarbans'
    assert valid.json()['participant_b'] == 'Saranda'
    assert valid.json()['participant_a_house'] == 'Sundarbans'
    assert valid.json()['participant_b_house'] == 'Saranda'
    same_house = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Invalid match', 'participant_a': 'Player C', 'participant_b': 'Player D', 'participant_a_house': 'Gir', 'participant_b_house': 'gir'
    })
    assert same_house.status_code == 422
    unknown_house = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Invalid match', 'participant_a': 'Player E', 'participant_b': 'Player F', 'participant_a_house': 'House A', 'participant_b_house': 'Kanha'
    })
    assert unknown_house.status_code == 422
    missing_house = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Missing affiliation', 'participant_a': 'Player G', 'participant_b': 'Player H'
    })
    assert missing_house.status_code == 422


def test_open_event_keeps_free_form_team_names():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    created = client.post('/api/admin/events', headers=headers, json={
        'name': 'Open Invitational', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Demonstration',
        'competition_mode': 'OPEN', 'published': False,
    })
    assert created.status_code == 200
    event = created.json()
    match = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Final', 'participant_a': 'Campus Select', 'participant_b': 'Guest Team'
    })
    assert match.status_code == 200
    assert match.json()['participant_a'] == 'Campus Select'



def test_inter_house_fixture_affiliations_can_be_updated_independently():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    event = client.post('/api/admin/events', headers=headers, json={
        'name': 'Inter-house Badminton', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Badminton',
        'competition_mode': 'INTER_HOUSE', 'published': False,
    }).json()
    created = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Men singles', 'participant_a': 'Player One', 'participant_b': 'Player Two',
        'participant_a_house': 'Sundarbans', 'participant_b_house': 'Saranda',
    })
    assert created.status_code == 200, created.text
    match_id = created.json()['id']

    updated = client.patch(f'/api/admin/matches/{match_id}', headers=headers, json={
        'participant_a_house': 'bandipur', 'participant_b_house': 'KAZIRANGA',
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()['participant_a'] == 'Bandipur'
    assert updated.json()['participant_b'] == 'Kaziranga'
    assert updated.json()['participant_a_house'] == 'Bandipur'
    assert updated.json()['participant_b_house'] == 'Kaziranga'

    same_house = client.patch(f'/api/admin/matches/{match_id}', headers=headers, json={
        'participant_b_house': 'BANDIPUR',
    })
    assert same_house.status_code == 422


def test_inter_house_result_can_be_entered_by_house_and_publicly_shows_affiliation():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    event = client.post('/api/admin/events', headers=headers, json={
        'name': 'Inter-house Table Tennis', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Table Tennis',
        'competition_mode': 'INTER_HOUSE', 'published': True,
    }).json()
    created = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Final', 'participant_a': 'Player A', 'participant_b': 'Player B',
        'participant_a_house': 'Sundarbans', 'participant_b_house': 'Saranda',
    })
    assert created.status_code == 200, created.text
    match_id = created.json()['id']

    submitted = client.post(f'/api/admin/matches/{match_id}/submit-result', headers=headers, json={
        'score': {'player_a': 21, 'player_b': 17}, 'result_summary': 'Player A won 21-17', 'winner': 'sundarbans',
    })
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()['winner'] == 'Sundarbans'
    assert client.post(f'/api/admin/matches/{match_id}/approve-result', headers=headers).status_code == 200
    assert client.post(f'/api/admin/matches/{match_id}/publish-result', headers=headers).status_code == 200

    public = client.get(f'/api/public/matches/{match_id}')
    assert public.status_code == 200
    assert public.json()['participant_a'] == 'Sundarbans'
    assert public.json()['participant_a_house'] == 'Sundarbans'
    assert public.json()['participant_b_house'] == 'Saranda'
    assert public.json()['winner'] == 'Sundarbans'


def test_inter_house_mode_cannot_be_enabled_until_existing_fixtures_have_house_affiliations():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    event = client.post('/api/admin/events', headers=headers, json={
        'name': 'Open Friendly', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Football',
        'competition_mode': 'OPEN', 'published': False,
    }).json()
    created = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Friendly', 'participant_a': 'Campus XI', 'participant_b': 'Guest XI',
    })
    assert created.status_code == 200
    rejected = client.patch(f"/api/admin/events/{event['id']}", headers=headers, json={'competition_mode': 'INTER_HOUSE'})
    assert rejected.status_code == 409

    fixture = client.patch(f"/api/admin/matches/{created.json()['id']}", headers=headers, json={
        'participant_a_house': 'Nilgiri', 'participant_b_house': 'Nallamala',
    })
    assert fixture.status_code == 200
    enabled = client.patch(f"/api/admin/events/{event['id']}", headers=headers, json={'competition_mode': 'INTER_HOUSE'})
    assert enabled.status_code == 200, enabled.text



def test_inter_house_athletics_requires_a_valid_house_affiliation():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    event = client.post('/api/admin/events', headers=headers, json={
        'name': 'Inter-house Track', 'category': 'ATHLETICS', 'sport_type': 'Track and Field',
        'competition_mode': 'INTER_HOUSE', 'published': False,
    }).json()
    payload = {
        'category_name': '100m', 'participant_name': 'Runner One',
        'performance_label': 'Finish time', 'performance_value': 12.5,
        'performance_unit': 'seconds', 'direction': 'ASC',
    }
    missing = client.post(f"/api/admin/events/{event['id']}/performances", headers=headers, json=payload)
    assert missing.status_code == 422
    invalid = client.post(f"/api/admin/events/{event['id']}/performances", headers=headers, json={**payload, 'house_name': 'House A'})
    assert invalid.status_code == 422
    valid = client.post(f"/api/admin/events/{event['id']}/performances", headers=headers, json={**payload, 'house_name': 'pichavram'})
    assert valid.status_code == 200, valid.text
    assert valid.json()['house_name'] == 'Pichavaram'



def test_health_check_includes_live_database_probe():
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json() == {
        'status': 'ok',
        'database': 'ok',
        'service': 'sports-at-paradox-2027',
    }


def test_postgres_urls_are_normalized_for_psycopg():
    from app.database import normalize_database_url

    assert normalize_database_url('postgres://user:pass@host/db') == 'postgresql+psycopg://user:pass@host/db'
    assert normalize_database_url('postgresql://user:pass@host/db') == 'postgresql+psycopg://user:pass@host/db'
    assert normalize_database_url('postgresql+psycopg://user:pass@host/db') == 'postgresql+psycopg://user:pass@host/db'


def test_production_settings_reject_missing_or_unsafe_cors_origins():
    import pytest
    from app.config import Settings, validate_runtime_settings

    base = {
        'app_env': 'production',
        'database_url': 'postgresql://user:pass@db.example.com/sports?sslmode=require',
        'jwt_secret': 'a-unique-secret-with-more-than-thirty-two-characters',
        'seed_demo': False,
    }
    with pytest.raises(RuntimeError, match='CORS_ORIGINS'):
        validate_runtime_settings(Settings(**base, cors_origins=[]))
    with pytest.raises(RuntimeError, match='exact HTTPS origins'):
        validate_runtime_settings(Settings(**base, cors_origins=['http://sports.example.com']))
    with pytest.raises(RuntimeError, match='wildcard origins'):
        validate_runtime_settings(Settings(**base, cors_origins=['*']))


def test_production_settings_require_postgres_and_disable_demo_seed():
    import pytest
    from app.config import Settings, validate_runtime_settings

    safe = {
        'app_env': 'production',
        'jwt_secret': 'a-unique-secret-with-more-than-thirty-two-characters',
        'cors_origins': ['https://sports.example.com'],
        'seed_demo': False,
    }
    with pytest.raises(RuntimeError, match='PostgreSQL DATABASE_URL'):
        validate_runtime_settings(Settings(**safe, database_url='sqlite:///./sports.db'))
    with pytest.raises(RuntimeError, match='SEED_DEMO'):
        validate_runtime_settings(Settings(**{**safe, 'seed_demo': True}, database_url='postgresql://user:pass@db/sports'))
    validate_runtime_settings(Settings(**safe, database_url='postgresql://user:pass@db/sports'))


def test_vercel_can_import_fastapi_entrypoint_before_runtime_env_is_injected():
    """Vercel build discovery must import app.main even before secrets are set."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    environment = dict(os.environ)
    environment["VERCEL"] = "1"
    environment.pop("APP_ENV", None)
    environment.pop("DATABASE_URL", None)
    environment.pop("JWT_SECRET", None)
    environment.pop("CORS_ORIGINS", None)
    backend_dir = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", "from fastapi import FastAPI; from app.main import app; assert isinstance(app, FastAPI); print('entrypoint-ok')"],
        cwd=backend_dir,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "entrypoint-ok"


def test_vercel_imports_without_build_secrets_but_rejects_requests_until_configured():
    import os
    import subprocess
    import sys
    from pathlib import Path

    environment = dict(os.environ)
    environment["VERCEL"] = "1"
    environment.pop("APP_ENV", None)
    environment.pop("DATABASE_URL", None)
    environment.pop("JWT_SECRET", None)
    environment.pop("CORS_ORIGINS", None)
    backend_dir = Path(__file__).resolve().parents[1]
    script = (
        "from fastapi.testclient import TestClient; from app.main import app; "
        "response = TestClient(app).get('/api/health'); "
        "assert response.status_code == 503, response.text; print('fails-closed-ok')"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=backend_dir,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "fails-closed-ok"


def test_vercel_environment_defaults_to_production_and_fails_closed():
    import os
    import subprocess
    import sys

    environment = dict(os.environ)
    environment["VERCEL"] = "1"
    environment.pop("APP_ENV", None)
    environment["DATABASE_URL"] = "postgresql://user:pass@db.example.com/sports?sslmode=require"
    environment["JWT_SECRET"] = "a-unique-secret-with-more-than-thirty-two-characters"
    environment["CORS_ORIGINS"] = "https://sports.example.com"
    result = subprocess.run(
        [sys.executable, "-c", "from app.config import settings; print(settings.app_env)"],
        env=environment, capture_output=True, text=True, check=True,
    )
    assert result.stdout.strip() == "production"


def test_inter_house_fixture_uses_only_official_house_names_as_sides():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {access}'}
    created = client.post('/api/admin/events', headers=headers, json={
        'name': 'House-only fixture test', 'category': 'PHYSICAL_SPORT',
        'sport_type': 'Test sport', 'competition_mode': 'INTER_HOUSE'
    })
    assert created.status_code == 200, created.text
    event_id = created.json()['id']
    fixture = client.post(f'/api/admin/events/{event_id}/matches', headers=headers, json={
        'title': 'League match', 'participant_a': 'custom name should be ignored',
        'participant_b': 'another custom name', 'participant_a_house': 'Sundarbans',
        'participant_b_house': 'Nilgiri', 'status': 'UPCOMING'
    })
    assert fixture.status_code == 200, fixture.text
    data = fixture.json()
    assert data['participant_a'] == 'Sundarbans'
    assert data['participant_b'] == 'Nilgiri'
    assert data['participant_a_house'] == 'Sundarbans'
    assert data['participant_b_house'] == 'Nilgiri'
    assert client.post(f'/api/admin/events/{event_id}/matches', headers=headers, json={
        'title': 'Invalid same-house fixture', 'participant_a_house': 'Sundarbans',
        'participant_b_house': 'Sundarbans'
    }).status_code == 422


def test_publishing_event_updates_public_feed_and_status():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {access}'}
    created = client.post('/api/admin/events', headers=headers, json={
        'name': 'Publish flow test', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Test sport'
    })
    assert created.status_code == 200, created.text
    event = created.json()
    assert event['published'] is False
    published = client.patch(f"/api/admin/events/{event['id']}", headers=headers, json={'published': True})
    assert published.status_code == 200, published.text
    assert published.json()['published'] is True
    assert published.json()['status'] == 'PUBLISHED'
    public_events = client.get('/api/public/events').json()
    assert any(item['slug'] == event['slug'] for item in public_events)
    hidden = client.patch(f"/api/admin/events/{event['id']}", headers=headers, json={'published': False})
    assert hidden.json()['status'] == 'DRAFT'
    assert not any(item['slug'] == event['slug'] for item in client.get('/api/public/events').json())


def test_fixture_group_name_is_saved_and_returned():
    core = token('core@sports.paradox', 'ParadoxCore2027!')
    headers = {'Authorization': f'Bearer {core}'}
    event = client.post('/api/admin/events', headers=headers, json={
        'name': 'Grouped House Football', 'category': 'PHYSICAL_SPORT', 'sport_type': 'Football',
        'competition_mode': 'INTER_HOUSE', 'published': True,
    }).json()
    created = client.post(f"/api/admin/events/{event['id']}/matches", headers=headers, json={
        'title': 'Group A opener', 'group_name': 'Group A', 'participant_a': 'Sundarbans', 'participant_b': 'Nilgiri',
    })
    assert created.status_code == 200, created.text
    assert created.json()['group_name'] == 'Group A'
    public = client.get(f"/api/public/events/{event['slug']}")
    assert public.status_code == 200
    assert public.json()['matches'][0]['group_name'] == 'Group A'


def test_command_centre_is_available_to_authorised_users():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    response = client.get('/api/admin/command-centre', headers={'Authorization': f'Bearer {access}'})
    assert response.status_code == 200
    payload = response.json()
    assert 'live_matches' in payload
    assert 'pending_results' in payload
    assert 'venue_conflicts' in payload


def test_round_robin_generation_creates_expected_fixture_count():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    with SessionLocal() as db:
        event = models.Event(slug='round-robin-test', name='Round Robin Test', category='PHYSICAL_SPORT', sport_type='Test', competition_mode='OPEN', published=False, status='DRAFT')
        db.add(event)
        db.commit()
        event_id = event.id
    response = client.post(
        f'/api/admin/events/{event_id}/generate/round-robin',
        headers={'Authorization': f'Bearer {access}'},
        json={'participants': ['Alpha', 'Bravo', 'Charlie', 'Delta'], 'group_name': 'Group A', 'venue': 'Test Court', 'first_match_at': '2027-01-23T09:00:00+05:30'},
    )
    assert response.status_code == 200, response.text
    assert response.json()['created'] == 6
    assert len(response.json()['matches']) == 6


def test_knockout_bracket_advances_published_winner():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    with SessionLocal() as db:
        event = models.Event(slug='knockout-test', name='Knockout Test', category='PHYSICAL_SPORT', sport_type='Test', competition_mode='OPEN', published=False, status='DRAFT')
        db.add(event)
        db.commit()
        event_id = event.id
    headers = {'Authorization': f'Bearer {access}'}
    generated = client.post(f'/api/admin/events/{event_id}/generate/single-elimination', headers=headers, json={'participants': ['Alpha', 'Bravo', 'Charlie', 'Delta']})
    assert generated.status_code == 200, generated.text
    matches = generated.json()['matches']
    assert generated.json()['created'] == 3
    first = matches[0]
    submitted = client.post(f"/api/admin/matches/{first['id']}/submit-result", headers=headers, json={'score': {'side_a': 2, 'side_b': 0}, 'winner': 'Alpha'})
    assert submitted.status_code == 200, submitted.text
    approved = client.post(f"/api/admin/matches/{first['id']}/approve-result", headers=headers)
    assert approved.status_code == 200, approved.text
    published = client.post(f"/api/admin/matches/{first['id']}/publish-result", headers=headers)
    assert published.status_code == 200, published.text
    refreshed = client.get(f'/api/admin/events/{event_id}/matches?limit=250', headers=headers)
    assert refreshed.status_code == 200
    next_match = next(m for m in refreshed.json() if m['id'] == first['next_match_id'])
    assert next_match['participant_a'] == 'Alpha'


def test_result_submission_idempotency_replays_same_request():
    access = token('core@sports.paradox', 'ParadoxCore2027!')
    with SessionLocal() as db:
        event = models.Event(slug='idempotency-test', name='Idempotency Test', category='PHYSICAL_SPORT', sport_type='Test', competition_mode='OPEN', published=False, status='DRAFT')
        db.add(event); db.flush()
        match = models.Match(event_id=event.id, title='Alpha vs Bravo', participant_a='Alpha', participant_b='Bravo', venue='Test')
        db.add(match); db.commit(); match_id = match.id
    headers = {'Authorization': f'Bearer {access}', 'Idempotency-Key': 'result-submit-test-0001'}
    payload = {'score': {'side_a': 1, 'side_b': 0}, 'winner': 'Alpha'}
    first = client.post(f'/api/admin/matches/{match_id}/submit-result', headers=headers, json=payload)
    second = client.post(f'/api/admin/matches/{match_id}/submit-result', headers=headers, json=payload)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()['result_state'] == 'SUBMITTED'
    duplicate_new_key = client.post(f'/api/admin/matches/{match_id}/submit-result', headers={**headers, 'Idempotency-Key': 'result-submit-test-0002'}, json=payload)
    assert duplicate_new_key.status_code == 409
