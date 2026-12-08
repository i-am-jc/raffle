from matching import find_similar

ROWS = [{"id": 1, "first_name": "Jon", "last_name": "Smith"},
        {"id": 2, "first_name": "María", "last_name": "García"},
        {"id": 3, "first_name": "Alice", "last_name": "Walker"}]


def ids(first, last):
    return [m["id"] for m in find_similar(first, last, ROWS)]


def test_typo(): assert ids("John", "Smith") == [1]
def test_swapped_order(): assert ids("Smith", "Jon") == [1]
def test_accents_ignored(): assert ids("Maria", "Garcia") == [2]
def test_unrelated(): assert ids("Zed", "Quux") == []
