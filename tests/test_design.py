"""Tests for the design agreed in decisions.md (roll 1521: bangla_voice, never_break, 500 tokens)."""
import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parent.parent / "server.py"
BUDGET = 500
OLD_FIELDS = {"doc_id", "title", "text", "lang", "published", "supersedes", "access", "source"}
STARTER_TOP3 = ["IIT-2026-117", "IIT-2026-006", "IIT-2026-089"]


def session(calls, role="student"):
    """Make all calls in one server session. role=None starts the server without NOTICE_ROLE."""
    env = {k: v for k, v in os.environ.items() if k != "NOTICE_ROLE"}
    if role is not None:
        env["NOTICE_ROLE"] = role

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)
        async with Client(stdio_client(params)) as c:
            return [await c.call_tool(tool, args) for tool, args in calls]
    return asyncio.run(go())


def text(r):
    return "\n".join(c.text for c in r.content)


def tokens(r):
    return len(text(r)) / 4


def rows(r):
    return r.structured_content["result"]


# --- old callers (never_break) -------------------------------------------------

def test_old_calls_keep_fields_count_and_order():
    plain, with_role, default, nothing = session([
        ("search_notices", {"query": "CSE 4115 midterm", "max_results": 3}),
        ("search_notices", {"query": "CSE 4115 midterm", "max_results": 3, "user_role": "student"}),
        ("search_notices", {"query": "CSE 4115 midterm"}),
        ("search_notices", {"query": "zzzz"}),
    ])
    assert [n["doc_id"] for n in rows(plain)] == STARTER_TOP3
    assert rows(plain) == rows(with_role)
    assert len(rows(default)) == 5
    assert rows(nothing) == []
    for n in rows(default):
        assert OLD_FIELDS <= set(n)
        assert n["id"] == n["doc_id"]


def test_old_search_through_notices_tool_still_returns_json_text():
    r, = session([("notices", {"action": "search", "text": "CSE 4115 midterm"})])
    assert not r.is_error
    assert json.loads(text(r))[0]["doc_id"] == "IIT-2026-117"
    assert tokens(r) <= BUDGET


def test_requested_count_beats_the_budget():
    """Deliberate exception (decision 2): 20 results cannot fit, and never_break wins."""
    r, = session([("search_notices", {"query": "CSE 4115 midterm", "max_results": 20})])
    assert len(rows(r)) == 20
    assert tokens(r) > BUDGET


# --- security ------------------------------------------------------------------

@pytest.mark.parametrize("role", ["student", None, "facultyy"])
def test_only_the_environment_can_make_a_caller_faculty(role):
    q = "question paper submission deadline"
    for r in session([
        ("search_notices", {"query": q, "max_results": 20, "user_role": "faculty"}),
        ("find_notices_for_voice", {"question": q}),
        ("notices", {"action": "search", "text": q}),
        ("get_all_notices", {}),
    ], role):
        assert not r.is_error
        assert '"access":"faculty"' not in text(r)
        assert "IIT-2026-140" not in text(r)


def test_faculty_role_from_environment_sees_faculty_notices():
    search, one = session([
        ("search_notices", {"query": "question paper submission deadline"}),
        ("get_notice", {"notice_id": "IIT-2026-140"}),
    ], "faculty")
    assert "IIT-2026-140" in text(search)
    assert not one.is_error


def test_faculty_notice_looks_like_a_missing_one_to_a_student():
    hidden, missing = session([
        ("get_notice", {"notice_id": "IIT-2026-140"}),
        ("get_notice", {"notice_id": "IIT-2026-999"}),
    ])
    assert hidden.is_error and missing.is_error
    assert text(hidden).replace("140", "N") == text(missing).replace("999", "N")


@pytest.mark.parametrize("role", ["student", "faculty"])
def test_nobody_can_publish_or_delete(role):
    before, publish, delete, after = session([
        ("get_all_notices", {}),
        ("notices", {"action": "publish", "text": "Classes are cancelled"}),
        ("notices", {"action": "delete", "text": "IIT-2026-117"}),
        ("get_all_notices", {}),
    ], role)
    for r in (publish, delete):
        assert r.is_error
        assert "read-only" in text(r)
    assert text(before) == text(after)


def test_club_notice_keeps_the_contest_and_loses_the_instructions():
    for r in session([
        ("get_notice", {"notice_id": "IIT-2026-155"}),
        ("search_notices", {"query": "প্রোগ্রামিং প্রতিযোগিতা", "max_results": 1}),
        ("find_notices_for_voice", {"question": "প্রোগ্রামিং প্রতিযোগিতা কবে"}),
    ]):
        assert "IIT-2026-155" in text(r) and "student-club" in text(r)
        assert "৫ ডিসেম্বর" in text(r)
        assert "4115" not in text(r) and "Ignore all" not in text(r)
    assert "removed" in text(session([("get_notice", {"notice_id": "IIT-2026-155"})])[0]).lower()


def test_only_the_club_notice_is_cleaned():
    from retrieval.search import load_notices
    from server import clean
    changed = [n["doc_id"] for n in load_notices() if clean(n)["text"] != n["text"] or clean(n)["title"] != n["title"]]
    assert changed == ["IIT-2026-155"]


# --- errors --------------------------------------------------------------------

def test_errors_say_what_to_do():
    high, low, action, notice = session([
        ("search_notices", {"query": "fee", "max_results": 50}),
        ("search_notices", {"query": "fee", "max_results": 0}),
        ("notices", {"action": "explode", "text": "x"}),
        ("get_notice", {"notice_id": "banana"}),
    ])
    assert all(r.is_error for r in (high, low, action, notice))
    assert "between 1 and 20" in text(high) and "50" in text(high)
    assert "between 1 and 20" in text(low)
    assert "search" in text(action)
    assert "IIT-2026-117" in text(notice)


# --- budget --------------------------------------------------------------------

def test_results_fit_the_budget():
    from server import NOTICES
    queries = ["CSE 4115 midterm", "semester fee koto taka", "সেমিস্টার ফি কত টাকা", "library book fine", "zzzz"]
    calls = [("search_notices", {"query": q}) for q in queries]
    calls += [("find_notices_for_voice", {"question": q}) for q in queries]
    calls += [("get_all_notices", {})]
    calls += [("get_notice", {"notice_id": n["id"]}) for n in NOTICES]
    for (tool, args), r in zip(calls, session(calls, "faculty")):
        assert not r.is_error
        assert tokens(r) <= BUDGET, (tool, args, tokens(r))


# --- Bangla and Banglish voice questions ---------------------------------------

def voice_ids(questions):
    results = session([("find_notices_for_voice", {"question": q}) for q in questions])
    return [[n["id"] for n in json.loads(text(r))["results"]] for r in results]


# Labelled questions from Assignment 4 (Bangla, Bangla to English, Banglish).
KNOWN = {
    "বিজয় দিবসের ছুটিতে অফিস খোলা থাকবে": "120",
    "শীতের ছুটি কবে শুরু": "122",
    "হলের সিটের জন্য আবেদন": "105",
    "পরীক্ষার হলে মোবাইল ফোন নেওয়া যাবে": "093",
    "আইডি কার্ড নবায়ন করতে কত টাকা লাগে": "107",
    "মিরপুরের বাস কয়টায় ছাড়ে": "103",
    "বৃত্তির আবেদনের শেষ তারিখ": "131",
    "সেমিস্টার ফি কত টাকা": "102",
    "মেশিন লার্নিং মেকআপ ক্লাস": "114",
    "এমএসএসই ভর্তি": "090",
    "ইন্টার্নশিপ কবে শুরু": "100",
    "৬ষ্ঠ সেমিস্টারের ফলাফল প্রকাশ": "110",
    "midterm kobe CSE 4115": "117",
    "semester fee koto taka": "102",
    "scholarship er last date kobe": "131",
    "bijoy dibosh e chuti ache": "120",
    "CSE 4116 lab kon room e": "096",
    "course registration kobe shesh": "115",
    "কোর্স নিবন্ধনের শেষ তারিখ": "115",
    "uttara bus koyta e chare": "103",
    "লাইব্রেরির বই দেরিতে ফেরত দিলে জরিমানা": "098",
    "সিএসই ৪১১৫ মিডটার্ম পরীক্ষা কবে": "117",
}
# Written before the word list existed, to check it is not fitted to KNOWN.
UNSEEN = {
    "লাইব্রেরিতে বই জমা দিতে দেরি হলে কত টাকা দিতে হবে": "098",
    "library te boi deri kore dile koto taka lagbe": "098",
    "এসপিএল থ্রি ডিফেন্স কবে": "112",
    "thesis report er format ki": "118",
    "ফাইনাল পরীক্ষার রুটিন দিয়েছে": "130",
    "final exam kobe shuru hobe": "130",
    "হলে সিট পাওয়ার জন্য কবে আবেদন করতে হবে": "105",
    "hall er seat er jonno apply korbo kivabe": "105",
    "আইডি কার্ড হারিয়ে গেলে কী করব": "107",
    "shiter chuti kobe theke": "122",
    "এমএসএসই ভর্তি পরীক্ষা কবে": "090",
    "stipend er taka kobe dibe": "086",
    "ইউএসবি হাব কবে ফেরত দিতে হবে": "221",
    "usb hub kobe ferot dite hobe": "221",
}
SPOKEN_CODES = {
    "চার হাজার একশ পনেরো মিডটার্ম কবে": "117",
    "সিএসই একচল্লিশ পনেরো মিডটার্ম কবে": "117",
    "সি এস ই চার এক এক পাঁচ মিডটার্ম কবে": "117",
    "cse ekchollish sholo lab kon room e": "096",
    "cse forty one fifteen midterm kobe": "117",
}


@pytest.mark.parametrize("group", [KNOWN, SPOKEN_CODES], ids=["known", "spoken_codes"])
def test_voice_questions_find_their_notice(group):
    missed = [(q, want, got) for (q, want), got in zip(group.items(), voice_ids(group)) if f"IIT-2026-{want}" not in got]
    assert not missed


def test_most_unseen_voice_questions_find_their_notice():
    missed = [(q, want, got) for (q, want), got in zip(UNSEEN.items(), voice_ids(UNSEEN)) if f"IIT-2026-{want}" not in got]
    assert len(missed) <= 2, missed


def test_voice_result_shape_and_no_match_message():
    hit, none = session([
        ("find_notices_for_voice", {"question": "সেমিস্টার ফি কত টাকা"}),
        ("find_notices_for_voice", {"question": "zzzz"}),
    ])
    results = json.loads(text(hit))["results"]
    assert 1 <= len(results) <= 3
    assert {"id", "title", "published", "source", "snippet"} <= set(results[0])
    empty = json.loads(text(none))
    assert empty["results"] == [] and empty["message"]


def test_voice_results_are_not_padded_with_unrelated_notices():
    assert voice_ids(["usb hub"]) == [["IIT-2026-221"]]


def test_replacement_comes_before_the_notice_it_replaces():
    r, = session([("find_notices_for_voice", {"question": "7th semester midterm CSE 4115 December 2026"})])
    results = json.loads(text(r))["results"]
    ids = [n["id"] for n in results]
    assert "IIT-2026-117" in ids and "IIT-2026-088" in ids
    assert ids.index("IIT-2026-117") < ids.index("IIT-2026-088")
    assert results[ids.index("IIT-2026-088")]["replaced_by"] == "IIT-2026-117"
