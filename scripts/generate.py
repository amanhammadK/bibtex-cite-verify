import json, random, os, math
from pathlib import Path

HERE = Path(__file__).parent
DATA_DIR = HERE.parent / "data"

        random.seed(19); cats=["cs.AI","cs.LG","cs.CL","stat.ML"]; out=[]
        for i in range(n):
            out.append({"id":f"2403.{10000+i}","title":f"On the {['efficiency','robustness','scalability'][i%3]} of neural methods {i}","authors":[f"Author {j}" for j in range(1,random.randint(2,4))],"abstract":"We propose a method that improves performance on benchmark tasks.","category":random.choice(cats),"published":f"2024-03-{(i%28)+1:02d}"})
        return out

import json, random, os, math
from pathlib import Path

HERE = Path(__file__).parent
DATA_DIR = HERE.parent / "data"

GENERATORS = {"arxiv-papers-dataset": gen_arxiv}

def main():
    name = "arxiv-papers-dataset"
    func = GENERATORS[name]
    data = func()
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "dataset.json"
    out.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Wrote {len(data)} records to {out}")

if __name__ == "__main__":
    main()
