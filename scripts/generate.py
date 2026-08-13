import json, random, os, math
from pathlib import Path
from datetime import datetime, timedelta

HERE = Path(__file__).parent
DATA_DIR = HERE.parent / "data"

def gen_arxiv(n=2000):
    random.seed(42)
    categories = ["cs.AI", "cs.LG", "cs.CV", "cs.CL", "cs.CR", "cs.DB", "cs.DC",
                  "cs.NE", "cs.RO", "stat.ML", "physics.optics", "math.CO",
                  "q-bio.GN", "eess.SP", "eess.IV"]
    cat_weights = [15, 20, 15, 12, 8, 6, 5, 5, 5, 10, 3, 3, 3, 3, 3]
    cat_citations = {"cs.AI": 30, "cs.LG": 35, "cs.CV": 28, "cs.CL": 22, "cs.CR": 15,
                     "cs.DB": 12, "cs.DC": 10, "cs.NE": 8, "cs.RO": 8, "stat.ML": 25,
                     "physics.optics": 5, "math.CO": 4, "q-bio.GN": 6, "eess.SP": 5, "eess.IV": 5}
    title_templates = [
        "Efficient {method} for {task} in {domain}",
        "A Survey of {topic} Methods for {application}",
        "Deep {architecture} for {task}: A {approach} Approach",
        "{method}: {description} for {domain}",
        "Towards {goal}: {technique} for {task}",
        "Improving {metric} in {task} via {method}",
        "Scalable {method} for Large-Scale {task}",
        "Neural {architecture} with {feature} for {task}",
        "{framework}: {description} for {domain}",
        "Learning to {task} with {method} and {technique}"
    ]
    methods = ["Transformers", "GANs", "VAEs", "Diffusion Models", "Reinforcement Learning",
               "Graph Neural Networks", "Attention Mechanisms", "Contrastive Learning",
               "Meta-Learning", "Self-Supervised Learning", "Federated Learning"]
    tasks = ["Image Classification", "Object Detection", "Text Generation", "Machine Translation",
             "Anomaly Detection", "Recommendation Systems", "Speech Recognition", "Drug Discovery",
             "Climate Modeling", "Autonomous Driving"]
    domains = ["Healthcare", "Finance", "Robotics", "NLP", "Computer Vision", "Bioinformatics",
               "Materials Science", "Climate Science", "Cybersecurity"]
    author_first = ["Smith", "Johnson", "Lee", "Wang", "Garcia", "Brown", "Miller", "Davis",
                    "Chen", "Kim", "Patel", "Singh", "Zhang", "Liu", "Anderson", "Taylor"]
    venues = ["NeurIPS", "ICML", "ICLR", "CVPR", "ACL", "AAAI", "EMNLP", "ECCV", "ICCV", "NAACL"]
    out = []
    base_time = datetime(2024, 1, 1)
    for i in range(n):
        cat = random.choices(categories, weights=cat_weights, k=1)[0]
        title = random.choice(title_templates).format(
            method=random.choice(methods), task=random.choice(tasks),
            domain=random.choice(domains), topic=random.choice(methods),
            application=random.choice(domains), architecture=random.choice(["Network","Model","Framework"]),
            approach=random.choice(["Novel","Unified","Hybrid","Efficient"]),
            goal="Better Generalization", technique=random.choice(methods),
            metric="Accuracy", feature="Multi-Modal Fusion",
            framework=random.choice(["BERT-GPT","AlphaFold-X","DeepMind-RL"]),
            description=random.choice(["A Deep Learning Approach","Scalable Solution","Transformer-Based Method"])
        )
        task_desc = random.choice(tasks).lower()
        method_desc = random.choice(methods).lower()
        domain_desc = random.choice(domains).lower()
        abstract = (f"We present a novel approach to {task_desc} using {method_desc}. "
                   f"Our method achieves state-of-the-art results on {domain_desc} benchmarks. "
                   f"We demonstrate {random.choice(['significant','improved','consistent'])} performance gains "
                   f"over existing baselines with {random.choice(['reduced','comparable','improved'])} computational cost.")
        submitted = base_time + timedelta(days=random.randint(0, 365))
        num_authors = random.choices([2,3,4,5,6], weights=[15,30,25,20,10], k=1)[0]
        authors = [f"A. {random.choice(author_first)}" for _ in range(num_authors)]
        has_venue = random.random() < 0.35
        venue = random.choice(venues) if has_venue else None
        base_citations = cat_citations.get(cat, 10)
        citation_age = max(0.1, 1.0 - (submitted - base_time).days / 730)
        citations = int(random.lognormvariate(math.log(base_citations), 1.2) * citation_age)
        downloads = int(citations * random.uniform(5, 20) + random.lognormvariate(4, 1))
        pages = random.choices(range(4, 25), weights=[5,10,20,25,15,10,5,3,2,1,1,1,1,1,1,1,1,1,1,1,1], k=1)[0]
        out.append({
            "id": f"arxiv_{i:06d}",
            "title": title,
            "abstract": abstract,
            "authors": authors,
            "categories": [cat] + random.sample([c for c in categories if c != cat], random.randint(0, 2)),
            "submitted_date": submitted.strftime("%Y-%m-%d"),
            "updated_date": (submitted + timedelta(days=random.randint(0, 30))).strftime("%Y-%m-%d"),
            "journal_ref": f"Proceedings of {venue} 2024" if has_venue else None,
            "doi": f"10.{random.randint(1000,9999)}/2024.{random.randint(10000,99999)}" if random.random() < 0.25 else None,
            "citations": citations,
            "downloads": downloads,
            "pages": pages,
            "author_count": num_authors,
            "primary_category": cat,
            "is_peer_reviewed": has_venue,
            "citation_per_author": round(citations / max(num_authors, 1), 1),
            "impact_factor": round(citations / max(downloads / 100, 1), 3),
            "month": submitted.month,
            "quarter": f"Q{(submitted.month - 1) // 3 + 1}",
        })
    return out

def main():
    data = gen_arxiv()
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "dataset.json"
    out.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Generated {len(data)} arXiv paper records")
    print(f"Saved to {out}")

if __name__ == "__main__":
    main()
