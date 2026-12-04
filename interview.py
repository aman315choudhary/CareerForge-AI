"""Mock interview: question bank, keyword/rubric scoring (offline) and session builder.
Each concept is (label, regex). A concept counts as covered when its regex is found in the answer."""
import random
import re


def C(label, pattern):
    return (label, pattern)


BANK = {
    "Python": [
        ("What is the difference between a list and a tuple in Python, and when would you choose each?",
         [C("lists are mutable (changeable in place)", r"(?<!im)mutable|can be (changed|modified)|modifiable"),
          C("tuples are immutable / fixed", r"immutable|cannot be (changed|modified)|can'?t be (changed|modified)|read[- ]only|fixed"),
          C("a use case (tuples as dict keys or fixed records, lists for growing data)", r"dict(ionary)? key|hashable|record|coordinates|growing|append|faster|memory")]),
        ("Explain how a Python generator works and why it is useful.",
         [C("the yield keyword", r"yield"), C("lazy / on-demand evaluation", r"lazy|on demand|one (at a time|by one)|iterator"),
          C("memory efficiency for large data", r"memory|large|stream")]),
    ],
    "SQL": [
        ("Explain the difference between INNER JOIN and LEFT JOIN with an example.",
         [C("INNER JOIN returns only matching rows", r"only (the )?(rows|records)? ?(that )?match|matching|both tables|intersection"),
          C("LEFT JOIN keeps all rows of the left table", r"all (the )?(rows|records)[^.]{0,30}left|left table|unmatched"),
          C("unmatched rows get NULLs", r"null|missing")]),
        ("What is the difference between WHERE and HAVING, and what is a window function?",
         [C("WHERE filters rows before grouping", r"where[^.]{0,40}(before|row)|before (the )?group"),
          C("HAVING filters groups after aggregation", r"having[^.]{0,40}(after|group|aggregat)|after (the )?(group|aggregat)"),
          C("window functions use OVER / PARTITION BY (rank, running totals)", r"over\b|partition|rank|row_number|running")]),
    ],
    "Statistics": [
        ("Explain a p-value in plain language and one common way it is misinterpreted.",
         [C("a probability, assuming the null hypothesis is true", r"null|probability|likelihood"),
          C("of results at least as extreme as observed", r"as extreme|at least as|more extreme|observed"),
          C("a misreading (not the chance the hypothesis is true; significance is not importance)", r"not the probability|does not mean|doesn'?t mean|effect size|practical|misinterpret|misuse|0\.05|alpha")]),
        ("What is the difference between Type I and Type II errors?",
         [C("Type I = false positive (rejecting a true null)", r"false positive|type (i|1)\b|reject(ing)? a true|incorrectly reject"),
          C("Type II = false negative (missing a real effect)", r"false negative|type (ii|2)\b|fail(ing)? to reject|miss"),
          C("the link to alpha / power", r"alpha|power|significance level|trade-?off")]),
    ],
    "Machine Learning": [
        ("What is overfitting, how do you detect it, and how can you reduce it?",
         [C("the model memorises training data / noise", r"memori[sz]|too well|noise|training data"),
          C("detect via validation or test gap, cross-validation, learning curves", r"validation|test (set|error|score)|gap|cross[- ]validation|learning curve"),
          C("fixes: regularisation, more data, simpler model, early stopping, dropout", r"regulari[sz]|more data|simpler|early stopping|dropout|pruning|\bl1\b|\bl2\b")]),
        ("How do you choose evaluation metrics for an imbalanced classification problem?",
         [C("accuracy can be misleading", r"accuracy (is|can be|may be) (misleading|bad)|not (just )?accuracy|misleading"),
          C("use precision, recall, F1 or PR-AUC", r"precision|recall|f1|pr[- ]?(curve|auc)|auc"),
          C("handle imbalance (class weights, resampling, SMOTE, threshold tuning, stratified splits)", r"smote|class weight|resampl|oversampl|undersampl|threshold|stratif")]),
    ],
    "Pandas/NumPy": [
        ("How would you handle missing values in a Pandas DataFrame?",
         [C("detect them (isnull / isna / info)", r"isnull|isna|info\(|\.info|detect|check"),
          C("drop rows or columns (dropna)", r"dropna|drop"),
          C("impute (fillna with mean, median, mode or model-based)", r"fillna|impute|imputation|mean|median|mode"),
          C("the choice depends on why the data is missing", r"depends|pattern|missing at random|why|domain|reason")]),
    ],
    "Data Visualization": [
        ("How do you decide which chart type to use, and what makes a chart misleading?",
         [C("match chart to the question (comparison, trend, distribution, relationship)", r"comparison|trend|distribution|relationship|categor|line chart|bar chart|scatter|histogram"),
          C("keep it clean (labels, colour, no clutter)", r"clutter|simple|clean|label|colou?r|legend"),
          C("misleading practices (truncated axis, 3D, cherry-picked ranges)", r"truncat|axis|scale|cherry|3d|distort|misleading")]),
    ],
    "Feature Engineering": [
        ("What is feature engineering? Give two examples and one risk.",
         [C("creating or transforming features from raw data", r"creat|transform|derive|new feature"),
          C("examples (encoding, scaling, binning, interactions, date parts, log transform)", r"encod|one-hot|scal|normali[sz]|binning|interaction|date|log transform|aggregat"),
          C("risk: data leakage or overfitting", r"leak|overfit|target")]),
    ],
    "Deep Learning": [
        ("Explain backpropagation and the vanishing gradient problem.",
         [C("gradients of the loss via the chain rule to update weights", r"gradient|chain rule|backward|weights|loss"),
          C("vanishing gradients: gradients shrink in deep nets (e.g. sigmoid)", r"vanish|shrink|very small|sigmoid|tanh"),
          C("mitigations (ReLU, residual connections, batch norm, LSTM, good initialisation)", r"relu|residual|skip|batch ?norm|lstm|gru|initiali[sz]")]),
    ],
    "Big Data (Spark)": [
        ("How is Spark different from Hadoop MapReduce, and what is lazy evaluation?",
         [C("in-memory processing, faster than disk-based MapReduce", r"in[- ]memory|memory|faster|disk"),
          C("lazy evaluation: transformations build a plan, actions trigger it", r"lazy|transformation|action|dag"),
          C("distributed data in partitions (RDD / DataFrame)", r"partition|cluster|distributed|rdd|dataframe")]),
    ],
    "Git": [
        ("Explain the difference between git merge and git rebase, and how you resolve a merge conflict.",
         [C("merge combines branches and keeps history with a merge commit", r"merge commit|preserv|combin|keeps? (the )?history"),
          C("rebase replays commits for a linear history (rewrites history)", r"linear|replay|reapply|rewrit|on top of"),
          C("resolve conflicts by editing the markers, then add and commit", r"conflict marker|<<<|edit|resolv|manual|git add|commit")]),
    ],
    "Data Storytelling": [
        ("How would you present a complex analysis to a non-technical manager?",
         [C("know the audience and avoid jargon", r"audience|stakeholder|non-?technical|manager|simple|jargon"),
          C("lead with the key insight / recommendation", r"insight|takeaway|key message|recommend|so what"),
          C("use clear visuals and a narrative", r"chart|visual|story|narrative"),
          C("end with the decision or next step and its impact", r"action|decision|next step|impact")]),
    ],
    "Cloud": [
        ("What is the difference between IaaS, PaaS and SaaS? Give an example of each.",
         [C("IaaS: raw infrastructure (e.g. EC2, virtual machines)", r"iaas|infrastructure|ec2|virtual machine|\bvm\b"),
          C("PaaS: a platform to run your code (e.g. App Engine, Heroku)", r"paas|platform|app engine|heroku|beanstalk"),
          C("SaaS: finished software (e.g. Gmail, Salesforce)", r"saas|software as|gmail|salesforce|office 365|microsoft 365")]),
    ],
    "Data Structures & Algorithms": [
        ("Explain the time complexity of searching in an unsorted array, a sorted array and a hash table.",
         [C("linear search is O(n)", r"o\(n\)|linear"),
          C("binary search on sorted data is O(log n)", r"binary search|o\(log ?n\)|logarithmic"),
          C("hash table lookup is O(1) on average (collisions matter)", r"hash|o\(1\)|constant|collision")]),
        ("When would you use a stack versus a queue? Give a real example.",
         [C("stack is LIFO (undo, recursion, parentheses matching)", r"lifo|last in|undo|recursion|call stack|backtrack|parenthes"),
          C("queue is FIFO (scheduling, BFS, buffers)", r"fifo|first in|bfs|breadth|schedul|buffer|print")]),
    ],
    "Docker": [
        ("What is the difference between a Docker image and a container?",
         [C("an image is a read-only template built from a Dockerfile", r"image|template|blueprint|read-only|layers|dockerfile"),
          C("a container is a running, isolated instance of an image", r"container|running|instance|isolated|process"),
          C("why it matters: reproducible, portable environments", r"reproduc|portab|consisten|environment|works on my machine")]),
    ],
    "MLOps": [
        ("What is MLOps and why is model monitoring important?",
         [C("automating the ML lifecycle (pipelines, versioning, CI/CD, deployment)", r"pipeline|deploy|version|ci/cd|lifecycle|automat|reproduc"),
          C("monitoring for data drift and performance decay", r"drift|monitor|degrad|decay|performance"),
          C("tools (MLflow, DVC, Airflow, model registry, experiment tracking)", r"mlflow|dvc|kubeflow|airflow|registry|experiment track")]),
    ],
    "NLP": [
        ("Explain tokenization and the difference between TF-IDF and word embeddings.",
         [C("tokenization splits text into tokens (words or subwords)", r"token|split|subword"),
          C("TF-IDF: sparse counts weighted by rarity across documents", r"tf-?idf|term frequency|inverse document|sparse"),
          C("embeddings: dense vectors that capture meaning / context", r"embedding|dense|semantic|word2vec|bert|context")]),
    ],
    "System Design": [
        ("How would you design a URL shortener at a high level?",
         [C("API: create a short link and redirect", r"api|endpoint|post|redirect"),
          C("generating unique short IDs (hash, base62, counter)", r"hash|base ?62|counter|unique id|encod"),
          C("storage and caching (key-value store, database, Redis)", r"database|key-value|nosql|redis|cache"),
          C("scaling (load balancer, replicas, sharding, availability)", r"scal|load balanc|replica|shard|partition|availab")]),
    ],
    "REST APIs": [
        ("What are the main HTTP methods in REST and what makes an API RESTful?",
         [C("GET, POST, PUT/PATCH and DELETE", r"\bget\b|\bpost\b|\bput\b|\bpatch\b|\bdelete\b"),
          C("stateless requests", r"stateless|no session|each request"),
          C("resources identified by URLs, with status codes and JSON", r"resource|url|endpoint|status code|json|\b(200|404|201)\b")]),
    ],
    "Excel": [
        ("How do lookup functions and pivot tables help in analysis?",
         [C("lookup functions (VLOOKUP / XLOOKUP / INDEX-MATCH)", r"vlookup|xlookup|lookup|index"),
          C("pivot tables summarise and group data quickly", r"pivot|summar|group|aggregat"),
          C("supporting features (cleaning, filters, conditional formatting, charts)", r"clean|formula|chart|conditional|filter")]),
    ],
    "Power BI/Tableau": [
        ("What is the difference between a dimension and a measure, and how do you make a dashboard interactive?",
         [C("dimensions are categorical attributes", r"dimension|category|descriptive|attribute"),
          C("measures are numeric values you aggregate (sum, KPI)", r"measure|numeric|aggregat|\bsum\b|metric|kpi"),
          C("interactivity (filters, slicers, drill-down, parameters, tooltips)", r"filter|slicer|drill|parameter|interactive|tooltip")]),
    ],
    "Databases": [
        ("What is normalization, and how do SQL and NoSQL databases differ?",
         [C("normalization removes redundancy and update anomalies (1NF-3NF)", r"normali[sz]|redundan|[123]nf|anomal"),
          C("SQL: relational tables, fixed schema, ACID", r"acid|schema|relational|tables|joins"),
          C("NoSQL: flexible schema, horizontal scaling (document, key-value)", r"nosql|flexible|document|key-value|horizontal|mongodb|base\b")]),
    ],
    "OOP": [
        ("Explain the four pillars of object-oriented programming with a short example.",
         [C("encapsulation", r"encapsulat"), C("inheritance", r"inherit"), C("polymorphism", r"polymorph"), C("abstraction", r"abstract")]),
    ],
    "Web Development": [
        ("What happens when you type a URL into the browser and press Enter?",
         [C("DNS resolves the domain to an IP address", r"dns|ip address|resolv"),
          C("an HTTP(S) request over TCP/TLS to the server", r"http|request|tcp|tls"),
          C("the server responds with HTML / data", r"server|response|html|backend"),
          C("the browser renders it (DOM, CSS, JavaScript)", r"render|css|javascript|dom")]),
    ],
    "Testing": [
        ("What is the difference between unit tests and integration tests, and why does coverage matter?",
         [C("unit tests check one function or class in isolation", r"unit|single function|isolat|mock"),
          C("integration tests check components working together", r"integration|together|interaction|database"),
          C("coverage gives confidence and catches regressions", r"coverage|regress|confidence|bug|ci\b")]),
    ],
}

PROJECT_Q = ("Walk me through your best project: the problem, your approach, the biggest challenge and the result.",
             [C("the problem or goal", r"problem|goal|objective|aim|needed|wanted"),
              C("your approach (tools, model, pipeline)", r"used|built|approach|model|pipeline|implemented|designed|developed"),
              C("a real challenge you faced", r"challeng|difficult|issue|struggl|bug|hard"),
              C("a measurable result", r"result|accuracy|improv|reduc|achiev|%|metric|outcome|\d")])

BEHAVIORAL = [
    "Tell me about a time you faced a tough deadline or setback in a team project and how you handled it.",
    "Tell me about a time you disagreed with a teammate. What did you do?",
    "Tell me about a mistake you made in a project and what you learned from it.",
]
STAR = {
    "Situation (set the scene)": r"\b(when|during|while|last (semester|year)|our team|my team|in my|at my|project)\b",
    "Task (your responsibility or goal)": r"\b(needed to|had to|goal|task|responsible|objective|aim|deadline)\b",
    "Action (what YOU did)": r"\bi (decided|built|created|organi[sz]ed|talked|spoke|led|fixed|wrote|implemented|planned|split|asked|proposed|worked|started|took|set up|reached out|suggested|learned)\b",
    "Result (outcome, ideally measurable)": r"(result|outcome|as a result|in the end|finally|improved|reduced|increased|saved|learned|learnt|\d)",
}


def build_session(t, snap, n_tech=4, seed=None):
    rng = random.Random(seed)
    gaps = [g["skill"] for g in snap["gaps"] if g["gap"] > 0 and g["skill"] in BANK]
    met = [g["skill"] for g in snap["gaps"] if g["gap"] == 0 and g["skill"] in BANK]
    picks = []
    for s, tag in [(x, "strength") for x in met[:1]] + [(x, "gap") for x in gaps[:3]] + [(x, "strength") for x in met[1:2]]:
        if s not in [p[0] for p in picks]:
            picks.append((s, tag))
    if len(picks) < n_tech:                              # top up from the role's other skills
        from taxonomy import CAREERS
        for s, _ in sorted(CAREERS[t.target_career].items(), key=lambda kv: -kv[1][1]):
            if s in BANK and s not in [p[0] for p in picks]:
                picks.append((s, "gap" if t.skills.get(s, 0) < CAREERS[t.target_career][s][0] else "strength"))
            if len(picks) >= n_tech:
                break
    items = []
    for s, tag in picks[:n_tech]:
        q, concepts = rng.choice(BANK[s])
        items.append({"kind": "tech", "skill": s, "tag": tag, "q": q, "concepts": concepts})
    if t.projects:
        items.append({"kind": "project", "skill": "Project deep-dive", "tag": "project", "q": PROJECT_Q[0], "concepts": PROJECT_Q[1]})
    items.append({"kind": "behavioral", "skill": "Behavioural", "tag": "behavioural", "q": rng.choice(BEHAVIORAL), "concepts": []})
    return {"items": items, "i": 0, "results": []}


def score_answer(item, answer):
    """Offline rubric scoring. Returns dict(score 0-10, covered[], missing[], tip)."""
    a = answer.lower()
    words = len(answer.split())
    if item["kind"] == "behavioral":
        hit = [k for k, p in STAR.items() if re.search(p, a)]
        miss = [k for k in STAR if k not in hit]
        score = 10 * (0.85 * len(hit) / len(STAR) + 0.15 * min(1, words / 60))
        tip = "Use the STAR structure and add a number to the result." if miss else "Good structure. Keep it under about 2 minutes."
    else:
        hit = [lbl for lbl, p in item["concepts"] if re.search(p, a)]
        miss = [lbl for lbl, p in item["concepts"] if not re.search(p, a)]
        score = 10 * (0.85 * len(hit) / len(item["concepts"]) + 0.15 * min(1, words / 30))
        tip = "Add a concrete example from a project." if not miss else "Cover the missing points and give one example."
    if words < 6:
        score = min(score, 1.5)
        tip = "That answer is too short. Aim for 3-5 sentences."
    return {"score": round(score, 1), "covered": hit, "missing": miss, "tip": tip}


def summarise(results):
    done = [r for r in results if r["score"] is not None]
    if not done:
        return "Interview ended with no answered questions."
    avg = sum(r["score"] for r in done) / len(done)
    best = max(done, key=lambda r: r["score"])
    worst = min(done, key=lambda r: r["score"])
    verdict = "Strong" if avg >= 7.5 else "Decent, with clear room to improve" if avg >= 5 else "Needs more preparation"
    lines = [f"**Interview complete. Average score: {avg:.1f}/10 ({verdict})**", ""]
    lines += [f"- {r['skill']}: {r['score']}/10" for r in done]
    lines += ["", f"Strongest: **{best['skill']}**. Weakest: **{worst['skill']}**. Revisit {worst['skill']} first, then try again with 'mock interview'."]
    return "\n".join(lines)
