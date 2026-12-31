from datetime import datetime, timezone

from app.config import settings

SERVICE = {"Authorization": f"Bearer {settings.service_api_key}"}
PHONE = "+15550100"


def save_call(hotel, room, headers=None):
    body = {
        "livekit_room_id": room,
        "caller_identity": "caller",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "status": "completed",
    }
    return hotel.call("POST", "/calls", headers, json=body).json()["id"]


def remember(hotel, room, headers=None, **changes):
    body = {"livekit_room_id": room, "summary": "Asked about parking.", "notes": [], **changes}
    return hotel.call("POST", "/callers/remember", headers, json=body)


def recall(hotel, headers=None, **body):
    return hotel.call("POST", "/callers/recall", headers, json=body).json()


def test_a_first_caller_is_not_known(hotel):
    assert recall(hotel) is None
    assert recall(hotel, SERVICE, phone=PHONE) is None
    assert recall(hotel, SERVICE) is None


def test_the_second_call_adds_to_the_memory(hotel):
    first = save_call(hotel, f"{hotel.id}-a")
    save_call(hotel, f"{hotel.id}-b")
    remember(hotel, f"{hotel.id}-a", name="Anna Miller", notes=["Likes a high floor"])
    assert remember(hotel, f"{hotel.id}-b", notes=["Likes a high floor", "Has a dog"]).status_code == 204

    known = recall(hotel)
    assert (known["name"], known["call_count"]) == ("Anna Miller", 2)
    assert known["notes"] == ["Likes a high floor", "Has a dog"]
    assert hotel.call("GET", f"/calls/{first}").json()["summary"] == "Asked about parking."


def test_each_caller_has_an_own_memory(hotel):
    save_call(hotel, f"{hotel.id}-phone", SERVICE)
    remember(hotel, f"{hotel.id}-phone", SERVICE, phone=PHONE, name="David Brown")
    assert recall(hotel, SERVICE, phone=PHONE)["name"] == "David Brown"
    assert recall(hotel, SERVICE, phone="+15550199") is None
    assert recall(hotel, phone=PHONE) is None


def test_a_member_cannot_write_on_the_call_of_someone_else(hotel):
    save_call(hotel, f"{hotel.id}-own")
    assert remember(hotel, f"{hotel.id}-own", hotel.member()).status_code == 404


def test_the_team_can_delete_a_memory(hotel):
    save_call(hotel, f"{hotel.id}-gone")
    remember(hotel, f"{hotel.id}-gone", name="Anna Miller")
    [caller] = hotel.call("GET", "/callers").json()
    member = hotel.member()
    assert hotel.call("GET", "/callers", member).status_code == 403
    assert hotel.call("DELETE", f"/callers/{caller['id']}", member).status_code == 403
    assert hotel.call("DELETE", f"/callers/{caller['id']}").status_code == 204
    assert recall(hotel) is None
