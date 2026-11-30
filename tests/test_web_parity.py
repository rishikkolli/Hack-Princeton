"""The website's JavaScript matcher must give the same answers as the Python one."""
import json
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path

import pytest

from aurora.matcher import assess, load_db

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    "I have a fever", "I've had headaches all week", "my throat hurts and I keep coughing",
    "no fever but a bad cough", "No fever. Cough.", "I don't have a fever", "so tired, no energy",
    "I have chest pain", "I can't breathe", "fever and a stiff neck", "I'm feeling healthy",
    "not good", "not feeling well", "I'm not sick", "banana", "sore throat",
    "Throwing up, diarrhea and I feel dizzy", "I’m short of breath and wheezing",
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_matches_python():
    script = (
        "const A=require(process.argv[1]);const db=require(process.argv[2]);"
        "const cases=JSON.parse(process.argv[3]);"
        "console.log(JSON.stringify(cases.map(t=>{const r=A.assess(t,db);"
        "return {status:r.status,conditions:r.conditions.map(c=>[c.id,c.matched]),"
        "red_flags:r.red_flags.map(f=>f.id)};})));"
    )
    out = subprocess.run(
        ["node", "-e", script, str(ROOT / "web/aurora.js"), str(ROOT / "aurora/data/symptoms.json"), json.dumps(CASES)],
        capture_output=True, text=True, check=True,
    ).stdout
    js = json.loads(out)
    db = load_db()
    for text, got in zip(CASES, js):
        py = asdict(assess(text, db))
        expected = {
            "status": py["status"],
            "conditions": [[c["id"], list(c["matched"])] for c in py["conditions"]],
            "red_flags": [f["id"] for f in py["red_flags"]],
        }
        assert got == expected, text
