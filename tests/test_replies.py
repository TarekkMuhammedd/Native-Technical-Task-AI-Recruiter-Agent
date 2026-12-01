from recruiter.replies import answer_question, classify_reply
from recruiter.roles import load_role

role = load_role("config/roles/senior_accountant.yaml")


def test_answers_location_and_hours_from_faq():
    a = answer_question(role, "Is this role onsite or hybrid? What are the working hours?", "Rana El-Sayed")
    assert a and a.startswith("Hi Rana")
    assert "Cairo" in a and "Sunday to Thursday" in a


def test_salary_is_escalated():
    assert answer_question(role, "What salary are you offering?", "A B") is None


def test_unknown_question_is_escalated():
    assert answer_question(role, "Is there a dress code?", "A B") is None


def test_confidential_client_name_never_in_answer():
    a = answer_question(role, "Where is it located and what are the hours?", "A B")
    assert a and role.client_name not in a


def test_not_interested_wins_over_question():
    assert classify_reply("No thanks, not interested. What is the salary?") == "not_interested"