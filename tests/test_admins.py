from admins import hash_email, is_super_admin


def test_both_super_admins_recognised_case_insensitively():
    assert is_super_admin("joma29@yahoo.com")
    assert is_super_admin("JOMA29@gmail.com ")


def test_others_rejected():
    assert not is_super_admin("someone@gmail.com")
    assert not is_super_admin("")
    assert not is_super_admin(None)


def test_plain_emails_not_in_source():
    src = open("admins.py").read()
    assert "joma29" not in src
    assert hash_email("a@b.c") != "a@b.c"
