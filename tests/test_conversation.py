from aurora.cli import main
from aurora.conversation import DISCLAIMER, HABIT_PROMPT, SYMPTOM_PROMPT, run_conversation


class ScriptedIO:
    def __init__(self, replies):
        self.replies = list(replies)
        self.said, self.shown = [], []

    def say(self, text):
        self.said.append(text)

    def show(self, text):
        self.shown.append(text)

    def listen(self):
        return self.replies.pop(0) if self.replies else None


def test_sick_flow_returns_articles():
    io = ScriptedIO(["I feel sick", "fever and a sore throat"])
    session = run_conversation(io)
    assert SYMPTOM_PROMPT in io.said
    assert [c.id for c in session["result"].conditions] == ["fever", "sore_throat"]
    assert any("mayoclinic.org" in s for s in io.shown)
    assert io.said[-1] == DISCLAIMER


def test_symptoms_in_first_answer_skip_the_symptom_question():
    io = ScriptedIO(["sick, I've got a cough"])
    session = run_conversation(io)
    assert SYMPTOM_PROMPT not in io.said
    assert session["result"].conditions[0].id == "cough"


def test_urls_are_shown_not_spoken():
    io = ScriptedIO(["sick", "headache"])
    run_conversation(io)
    assert not any("http" in s for s in io.said)


def test_healthy_flow():
    io = ScriptedIO(["I'm feeling great", "yoga and running"])
    session = run_conversation(io)
    assert HABIT_PROMPT in io.said
    assert session["status"] == "healthy"
    assert session["transcript"] == ["I'm feeling great", "yoga and running"]


def test_unclear_answer_gets_one_clarifying_question():
    io = ScriptedIO(["hmm", "sick", "vomiting"])
    session = run_conversation(io)
    assert session["result"].conditions[0].id == "stomach"


def test_red_flag_is_said_first():
    io = ScriptedIO(["sick", "chest pain and a cough"])
    run_conversation(io)
    report = io.said[io.said.index(SYMPTOM_PROMPT) + 1:]
    assert report[0].startswith("IMPORTANT")


def test_silence_ends_politely():
    io = ScriptedIO([])
    session = run_conversation(io)
    assert session["status"] is None
    assert "try again" in io.said[-1]


def test_cli_once(capsys):
    assert main(["--once", "fever"]) == 0
    assert "mayoclinic.org" in capsys.readouterr().out


def test_cli_log(tmp_path, monkeypatch):
    answers = iter(["sick", "cough"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    log = tmp_path / "sessions.jsonl"
    assert main(["--log", str(log)]) == 0
    assert '"conditions": ["cough"]' in log.read_text()
