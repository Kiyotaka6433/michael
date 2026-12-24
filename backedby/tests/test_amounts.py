import pytest

from backedby import Checker
from backedby.amounts import contradiction, exact


@pytest.mark.parametrize("claim, source, rewritten", [
    ("It has 60 % based on more than 78 reviews.", "It holds 60 %, based on 80 reviews.", "It has 60 % based on 80 reviews."),
    ("Dope has under 30 critics on Metacritic.", "It has 72 out of 100, based on 28 critics.",
     "Dope has 28 critics on Metacritic."),
    ("The album sold over 1.4 million copies.", "The album has sold 1,735,880 copies.", "The album sold 1,735,880 copies."),
    ("It had more than 13 million views.", "The video has 14.2 million hits.", "It had 14.2 million views."),
    ("It earned at least $5 million.", "It earned $5 million.", "It earned $5 million."),
    ("It was filmed after 1981.", "It was filmed in fall 1984 in Florida.", "It was filmed in 1984."),
    ("More than 12,000 patients were isolated.", "12,878 patients are isolated.", "12,878 patients were isolated."),
    ("It sold more than 9 million copies.", "It sold more than 10 million copies.", "It sold more than 10 million copies."),
    ("It has an average rating of under 7.6/10.", "It has an average rating of 7.5/10.", "It has an average rating of 7.5/10."),
    ("It has a score greater than 48.", "The show holds a score of 67 out of 100.", "It has a score 67."),
    ("It grossed $41 million at home, for a total of under $48 million.", "It grossed $41 million, a total of $47.1 million.",
     "It grossed $41 million at home, for a total of $47.1 million."),
    ("There have been 17 cases with more than 1,100 recoveries.", "There were 17 cases with 1,107 recoveries.",
     "There have been 17 cases with 1,107 recoveries."),
    ("Italy had 7 cases, including more than 48,000 recovered patients.", "Italy had 7 cases and 48,877 recoveries.",
     "Italy had 7 cases, including 48,877 recovered patients."),
])
def test_the_number_of_the_source_takes_the_place_of_the_comparison(claim, source, rewritten):
    assert rewritten in [e.text for e in exact(claim, source)]


@pytest.mark.parametrize("claim, source", [
    ("It has more than 78 reviews.", "It has 78 reviews."),                          # not more
    ("It has more than 78 reviews.", "It has 70 reviews."),
    ("It sold under 12 million copies.", "It sold more than 10 million copies."),    # a lower bound proves no upper one
    ("It sold more than 10 million copies.", "It sold less than 12 million copies."),
    ("It sold more than 10 million copies.", "It sold about 10.1 million copies."),  # "about" is not a number to compare
    ("It has a rating of more than 60 %.", "It has 62 reviews."),                    # a share is not a count
    ("It earned more than $50.", "It has 62 reviews."),
    ("It has more than 78 reviews.", "It was made in 1994."),                        # a year is not a count
    ("It was made after 1981.", "It has 1990 reviews."),
    ("It cost more than 60 million.", "It cost 65–80 million."),                     # a range
    ("It has more than 22 reviews.", "It scored 43 out of 100, based on 20 critics."),   # a score is not a count
    ("It has more than 6 reviews.", "It has an average score of 7, based on 5 critics."),
    ("It was seen by less than 200 people.", "It scored 5.9/10 from 207 critics."),
    ("It has less than 134 deaths.", "As of April 15, 2020, 136 deaths were reported."),    # a day is not a count
    ("It has less than 134 deaths.", "As of 15 April 2020, 136 deaths were reported."),
    ("It has less than 9 employees.", "It has 9.5 employees and 1.5 managers."),            # nobody counts 1.5 people
    # the closest number says otherwise: one further away that fits is most likely about something else
    ("There were under 8,000 cases.", "There have been 9,172 confirmed, 463 deaths, and 724 recoveries."),
    ("It earned less than $87 million.", "It grossed $87 million against a budget of $50 million."),
    ("More than 23 people had died.", "Cases were found in 25 provinces, with 23 recorded deaths."),
    ("It has more than 435 victims.", "The total is 3,400: 3,100 in the north and about 425 in the south."),
])
def test_what_arithmetic_does_not_prove(claim, source):
    assert exact(claim, source) == []


@pytest.mark.parametrize("claim", [
    "Temperatures above 30 degrees kill the virus.",                 # one case of 35 degrees proves no rule
    "The virus dies at temperatures above 30 degrees.",
    "Children under 18 were not allowed to vote.",
    "Patients with more than 3 symptoms died sooner.",
    "The drug helps patients with more than 3 symptoms.",
    "More than 3 drinks a day harm the liver.",
    "It did not earn more than 5 million.",
    "You can win more than 5 prizes.",
    "Every town has more than 5 schools.",
    "It improved over 3 years.",                                     # "over" means "during" here
    "It opened before April 30, 2020.",
    "A normal heart rate is under 100.",
    "Adults need speed over 100.",
    "Young adults have more than 25 teeth.",
    "It has 78 reviews.",
])
def test_sentences_that_state_a_rule_or_no_amount_are_left_alone(claim):
    assert exact(claim, "It was 35 degrees, 16 children, 5 symptoms, 6 drinks, 7 prizes, 4 years, 29 days, 80 reviews.") == []


@pytest.mark.parametrize("claim, source", [
    ("Laptops cost more than $500.", "The laptop cost $700."),
    ("Teachers earn less than $60,000.", "The teacher earned $48,000 last year."),
    ("Fevers are over 38 degrees.", "Her fever was 39 degrees."),
])
def test_one_case_proves_nothing_about_all_of_them(claim, source, judge):
    assert exact(claim, source) == []
    assert Checker(judge=judge({("", claim): (0.99, 0.0)})).check(claim, {"a.md": source}).sentences[0].verdict == "unsupported"


@pytest.mark.parametrize("claim, source", [
    ("The Rams have more than 60 players.", "The Rams have 62 players."),
    ("There are more than 60 cases in Bulgaria.", "There are 62 cases in Bulgaria."),
    ("Mirrors has more than 60 million views.", "Mirrors has 62 million views."),
    ("Teachers earned less than $60,000 in 1990.", "Teachers earned $48,000 in 1990."),
])
def test_named_things_and_past_events_are_no_rules(claim, source):
    assert exact(claim, source)


def test_all_comparisons_of_a_sentence_are_replaced_together():
    found = exact("It has more than 60 % based on more than 38 reviews.", "It has 62 %, based on 39 reviews.")
    assert [e.text for e in found] == ["It has 62 % based on 39 reviews."]
    assert found[0].how == "the source says 62 (more than 60) and 39 (more than 38)"
    assert exact("It has more than 60 % based on more than 40 reviews.", "It has 62 %, based on 39 reviews.") == []


def test_more_than_the_exact_number_is_wrong():
    assert contradiction("The club won more than 65 titles.", "The club won 65 titles, more than any other.") \
        == "the source says 65, not more than 65"
    assert contradiction("The club won more than 65 titles.", "The club won more than 65 titles.") is None
    assert contradiction("The club won at least 65 titles.", "The club won 65 titles.") is None
    assert contradiction("The club won more than 65 titles.", "The club won 70 titles.") is None
    # "after 2016" and "since 2016" can mean the same
    assert contradiction("The club reached the top ten after 2016.", "It is their first top-ten finish since 2016.") is None


SOURCE = {"film.md": "# Dope\n\nDope holds a rating of 90 %, based on 67 reviews.\n"}


def test_the_model_judges_the_words_and_code_the_numbers(judge):
    claim, asked = "Dope holds a rating of 90 % based on more than 60 reviews.", "Dope holds a rating of 90 % based on 67 reviews."
    s = Checker(judge=judge({("67 reviews", asked): (0.98, 0.0)})).check(claim, SOURCE).sentences[0]
    assert (s.verdict, s.text) == ("supported", claim)
    assert s.note == "the source says 67 (more than 60)" and s.quotes[0]["quote"].endswith("67 reviews.")


def test_the_words_still_have_to_be_proven(judge):
    claim = "Dope holds a rating of 90 % based on more than 60 reviews."
    fake = judge()
    assert Checker(judge=fake).check(claim, SOURCE).sentences[0].verdict == "unsupported"
    assert any("67 reviews" in sentence for _, sentence in fake.asked)


def test_other_numbers_still_have_to_be_in_the_source(judge):
    claim = "Dope holds a rating of 95 % based on more than 60 reviews."
    fake = judge({("", "Dope holds a rating of 95 % based on 67 reviews."): (0.99, 0.0)})
    assert Checker(judge=fake).check(claim, SOURCE).sentences[0].verdict == "unsupported"


def test_the_model_can_not_overrule_the_arithmetic(judge):
    claim = "Dope holds a rating based on more than 67 reviews."
    s = Checker(judge=judge({("", claim): (0.99, 0.0)})).check(claim, SOURCE).sentences[0]
    assert s.verdict == "unsupported" and s.note == "the source says 67, not more than 67"


def test_a_partial_sentence_does_not_claim_what_the_source_says(judge):
    claim = "Dope holds a rating of 90 % based on more than 60 reviews."
    s = Checker(judge=judge({("67 reviews", "Dope holds a rating of 90 % based on 67 reviews."): (0.7, 0.0)})).check(claim, SOURCE).sentences[0]
    assert s.verdict == "partial" and "the source says" not in s.note


def test_the_number_of_the_source_is_named_for_a_sentence_proven_in_two_halves(judge):
    claim = "Dope has more than 60 reviews and won three prizes."
    sources = {"film.md": "# Dope\n\nDope has 67 reviews.\n\nDope won three prizes.\n"}
    fake = judge({("67 reviews", "Dope has 67 reviews."): (0.98, 0.0), ("three prizes", "Dope won three prizes."): (0.98, 0.0)})
    s = Checker(judge=fake).check(claim, sources).sentences[0]
    assert s.verdict == "supported" and "the source says 67 (more than 60)" in s.note
