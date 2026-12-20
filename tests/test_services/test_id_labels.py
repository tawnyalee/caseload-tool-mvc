from src.services.id_labels import ids_by_label, unique_labels


def test_unique_names_are_their_own_labels():
    assert unique_labels([("a1", "Welcome"), ("b2", "Reminder")]) == {"a1": "Welcome", "b2": "Reminder"}


def test_repeated_names_get_the_start_of_their_id():
    labels = unique_labels([("aaaa1111", "Welcome"), ("bbbb2222", "Welcome"), ("c3", "Other")])
    assert labels == {"aaaa1111": "Welcome (aaaa)", "bbbb2222": "Welcome (bbbb)", "c3": "Other"}


def test_ids_that_start_alike_still_get_different_labels():
    labels = unique_labels([("abcd1", "X"), ("abcd2", "X")])
    assert len(set(labels.values())) == 2
    assert ids_by_label([("abcd1", "X"), ("abcd2", "X")]) == {label: rid for rid, label in labels.items()}


def test_a_name_that_looks_like_another_label_cannot_collide():
    labels = unique_labels([("aaaa1", "W"), ("bbbb2", "W"), ("c3", "W (aaaa)")])
    assert len(set(labels.values())) == 3
