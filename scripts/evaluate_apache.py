"""Replay locally downloaded Apache mail; usage: python -m scripts.evaluate_apache DIR RUN [PORT]."""
import json
from pathlib import Path
from agents.intake import RELEASE_SYSTEM, OllamaExtractor, connect, scan, reviews
import re
import sys

def main():
    base=Path(sys.argv[1]).resolve()
    proof=base/sys.argv[2]
    inbox=proof/"inbox"
    inbox.mkdir(parents=True)
    sources=[
    ("superset","superset-7.0.0rc1","opened"),
    ("q81dk30hv4psr0jmld444qytx95trnbv","superset-7.0.0rc1",None),
    ("wxlqkx64bx77s97q6rtpxlcxzm2xm28q","superset-7.0.0rc1",None),
    ("ojhmmqc6wg86wcn95r8mlqtsy1szcqw6","polaris-1.9.0rc0",None),
    ("y5qs9omxb6cv368nsxvvnpvd7t9nyo74","polaris-1.9.0rc0","cancelled"),
    ("4pdw79ckcqf3ttyvzhotot28w1yjohb4","polaris-1.9.0rc1","approved"),
    ]
    extra=base/"polaris-open.json"
    if extra.exists():
        sources.insert(3,("polaris-open","polaris-1.9.0rc0","opened"))
    extractor=OllamaExtractor("qwen2.5-coder:3b",int(sys.argv[3]) if len(sys.argv)>3 else 11434,RELEASE_SYSTEM)
    db=connect(proof/"run.sqlite3")
    matches=0
    for idx,(name,scope,want) in enumerate(sources):
        msg=json.loads((base/(name+".json")).read_text(encoding="utf-8"))["emails"][0]
        key=msg["mid"]
        # Keep subject and authored text, drop visible quoted lines and email addresses.
        body=re.sub(r"[-.\w]+@[-.\w]+", "[email]", msg["body"])
        body="\n".join(l for l in body.splitlines() if not l.lstrip().startswith(">"))
        body="Subject: "+msg["subject"]+"\n\n"+body[:4100]
        name=f"{idx:02d}.json"
        (inbox/name).write_text(json.dumps({"message_id":key,"offer_id":scope,"body":body}),encoding="utf-8")
        outcome=scan(db,inbox,extractor,fields=("release_vote",))
        rows=db.execute("SELECT value,quote FROM facts WHERE message_id=?",(key,)).fetchall()
        actual=rows[0][0] if rows else None
        match=want==actual and bool(outcome.get("processed") or outcome.get("no_claims"))
        matches+=bool(match)
        print(json.dumps({"idx":idx,"source_id":key,"expected":want,"actual":actual,"state":outcome,"match":bool(match)}),flush=True)
    print(json.dumps({"score":[matches,len(sources)],"reviews":[{k:r[k] for k in ("status","field","previous_id","message_id","previous_value","new_value")} for r in reviews(db)],"replay":scan(db,inbox,extractor,fields=("release_vote",))}),flush=True)
    db.close()


if __name__ == '__main__':
    main()
