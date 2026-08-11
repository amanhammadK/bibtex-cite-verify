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
    authors_pool = [f"A. {random.choice(['Smith','Johnson','Lee','Wang','Garcia','Brown','Miller','Davis'])}" for _ in range(50)]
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
        abstract = f"We present a novel approach to {random.choice(tasks).lower()} using {random.choice(methods).lower()}. " \
                   f"Our method achieves state-of-the-art results on {random.choice(domains).lower()} benchmarks. " \
                   f"We demonstrate {random.choice(['significant','improved','consistent'])} performance gains " \
                   f"over existing baselines with {random.choice(['reduced','comparable','improved'])} computational cost."
        submitted = base_time + timedelta(days=random.randint(0, 365))
        authors = random.sample(authors_pool, random.randint(2, 6))
        out.append({
            "id": f"arxiv_{i:06d}",
            "title": title,
            "abstract": abstract,
            "authors": authors,
            "categories": [cat] + random.sample(categories, random.randint(0, 2)),
            "submitted_date": submitted.strftime("%Y-%m-%d"),
            "updated_date": (submitted + timedelta(days=random.randint(0, 30))).strftime("%Y-%m-%d"),
            "journal_ref": f"Proceedings of {random.choice(['NeurIPS','ICML','ICLR','CVPR','ACL','AAAI'])} 2024" if random.random() < 0.3 else None,
            "doi": f"10.{random.randint(1000,9999)}/2024.{random.randint(10000,99999)}" if random.random() < 0.2 else None,
            "citations": random.randint(0, 500),
            "downloads": random.randint(10, 10000),
            "pages": random.randint(5, 30),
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
