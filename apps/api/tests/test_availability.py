from datetime import date

import pytest

from app.services.booking import Stay, nearest_free, rooms_free, same_guest


def march(start, end):
    return Stay(date(2027, 3, start), date(2027, 3, end))


def test_an_empty_hotel_has_every_room():
    assert rooms_free(3, [], march(1, 4)) == 3


def test_the_fullest_night_decides():
    taken = [march(1, 3), march(2, 3), march(3, 5)]
    assert rooms_free(3, taken, march(1, 5)) == 1


def test_a_room_is_free_again_on_the_day_of_leaving():
    assert rooms_free(1, [march(1, 3)], march(3, 5)) == 1
    assert rooms_free(1, [march(3, 5)], march(1, 3)) == 1


def test_free_rooms_never_go_below_zero():
    assert rooms_free(1, [march(1, 3), march(1, 3)], march(1, 2)) == 0


def test_the_nearest_dates_are_offered_first():
    taken = [march(10, 12)]
    assert nearest_free(1, taken, march(10, 12), date(2027, 3, 1)) == [march(12, 14), march(8, 10)]


def test_past_dates_are_not_offered():
    taken = [march(10, 12)]
    assert nearest_free(1, taken, march(10, 12), date(2027, 3, 10)) == [
        march(12, 14),
        march(13, 15),
    ]


@pytest.mark.parametrize(
    ("said", "booked", "same"),
    [
        ("Anna Miller", "Anna Miller", True),
        ("miss Ana Miller", "Anna Miller", True),
        ("Miller", "Anna Miller", False),
        ("Anna", "Anna Miller", False),
        ("Anna Mitchell", "Anna Miller", False),
        ("", "Anna Miller", False),
    ],
)
def test_a_guest_is_known_by_the_full_name(said, booked, same):
    assert same_guest(said, booked) is same
