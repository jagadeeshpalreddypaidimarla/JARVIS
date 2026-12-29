"""Temporary profile used only by the optional dashboard logic test."""
import json
from pathlib import Path
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import Bridge, Engine


def main():
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        e=Engine(d,{"Workspace":d})
        api=Bridge(e)
        for line in sys.stdin:
            name,args=json.loads(line)
            if name not in {"snapshot","submit","save","stop","review","clear"}:
                raise ValueError
            print(json.dumps(getattr(api,name)(*args)),flush=True)
        assert (d/"Projects").is_dir()
        assert not (d/"Sample.txt").exists()
        e.journal.db.close()

if __name__=="__main__":
    main()
