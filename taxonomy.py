"""Skill catalog, career requirements, prerequisites and project catalog.
This is the knowledge base behind the Career Digital Twin."""

# ease: 1 (hard) .. 5 (easy to learn); demand: 1..5 market demand; hours: typical hours to reach working level
SKILLS = {
    "Python": dict(cat="Programming", ease=4, demand=5, hours=60, res="Python for Everybody + 30 practice problems"),
    "SQL": dict(cat="Data", ease=4, demand=5, hours=40, res="Mode SQL tutorial + 50 LeetCode/HackerRank SQL problems"),
    "Statistics": dict(cat="Math", ease=3, demand=5, hours=70, res="Khan Academy statistics + Think Stats"),
    "Machine Learning": dict(cat="ML", ease=2, demand=5, hours=100, res="Andrew Ng ML Specialization + scikit-learn docs"),
    "Deep Learning": dict(cat="ML", ease=2, demand=4, hours=100, res="fast.ai Practical Deep Learning"),
    "NLP": dict(cat="ML", ease=2, demand=4, hours=80, res="Hugging Face NLP course"),
    "Data Visualization": dict(cat="Data", ease=4, demand=4, hours=30, res="Matplotlib/Seaborn/Plotly docs + Storytelling with Data"),
    "Excel": dict(cat="Data", ease=5, demand=4, hours=20, res="Microsoft Excel for Data Analysis (pivots, lookups)"),
    "Power BI/Tableau": dict(cat="Data", ease=4, demand=4, hours=35, res="Power BI / Tableau official learning paths"),
    "Pandas/NumPy": dict(cat="Programming", ease=4, demand=5, hours=40, res="Pandas docs + Kaggle Pandas micro-course"),
    "Data Structures & Algorithms": dict(cat="CS", ease=2, demand=5, hours=120, res="NeetCode 150 / Striver SDE sheet"),
    "Git": dict(cat="Tools", ease=5, demand=4, hours=10, res="Pro Git book (chapters 1-3)"),
    "Cloud": dict(cat="Tools", ease=3, demand=4, hours=50, res="AWS Cloud Practitioner / Azure Fundamentals"),
    "Docker": dict(cat="Tools", ease=3, demand=4, hours=25, res="Docker official getting-started + containerise one project"),
    "MLOps": dict(cat="ML", ease=2, demand=4, hours=60, res="MLflow docs + Made With ML"),
    "System Design": dict(cat="CS", ease=2, demand=4, hours=80, res="Designing Data-Intensive Applications (selected chapters)"),
    "Web Development": dict(cat="Programming", ease=3, demand=4, hours=70, res="The Odin Project / freeCodeCamp"),
    "REST APIs": dict(cat="Programming", ease=4, demand=4, hours=25, res="FastAPI tutorial"),
    "Big Data (Spark)": dict(cat="Data", ease=2, demand=3, hours=60, res="PySpark docs + Databricks Academy"),
    "Feature Engineering": dict(cat="ML", ease=3, demand=4, hours=35, res="Kaggle Feature Engineering micro-course"),
    "Data Storytelling": dict(cat="Soft", ease=3, demand=4, hours=25, res="Storytelling with Data + present one analysis"),
    "OOP": dict(cat="CS", ease=3, demand=4, hours=45, res="Java/C++/Python OOP course + design-pattern basics"),
    "Databases": dict(cat="CS", ease=3, demand=4, hours=45, res="CMU/Stanford intro DB lectures + build a normalised schema"),
    "Testing": dict(cat="Tools", ease=4, demand=3, hours=20, res="pytest docs + test an existing project"),
}

# career -> {skill: (required_level 1..5, importance 1..5)}
CAREERS = {
    "Data Scientist": {
        "Python": (4, 5), "SQL": (4, 4), "Statistics": (4, 5), "Machine Learning": (4, 5),
        "Pandas/NumPy": (4, 4), "Data Visualization": (3, 3), "Feature Engineering": (3, 4),
        "Deep Learning": (3, 3), "Big Data (Spark)": (2, 2), "Git": (3, 2),
        "Data Storytelling": (3, 3), "Cloud": (2, 2),
    },
    "ML Engineer": {
        "Python": (5, 5), "Machine Learning": (4, 5), "Deep Learning": (4, 5),
        "Data Structures & Algorithms": (3, 4), "Docker": (3, 4), "MLOps": (3, 5),
        "Cloud": (3, 4), "Git": (4, 3), "SQL": (3, 3), "Pandas/NumPy": (4, 4),
        "NLP": (3, 3), "System Design": (3, 3), "REST APIs": (3, 3),
    },
    "Data Analyst": {
        "SQL": (5, 5), "Excel": (4, 4), "Power BI/Tableau": (4, 5), "Statistics": (3, 4),
        "Data Visualization": (4, 4), "Python": (3, 4), "Pandas/NumPy": (3, 3),
        "Data Storytelling": (4, 4), "Databases": (3, 2),
    },
    "Software Developer": {
        "Data Structures & Algorithms": (4, 5), "OOP": (4, 4), "Python": (3, 3), "Databases": (3, 4),
        "SQL": (3, 3), "Web Development": (4, 4), "REST APIs": (4, 4), "Git": (4, 4),
        "System Design": (3, 4), "Testing": (3, 3), "Docker": (2, 2), "Cloud": (2, 3),
    },
}

# skill -> prerequisites (used to order the roadmap)
PREREQ = {
    "Machine Learning": ["Python", "Statistics", "Pandas/NumPy"],
    "Deep Learning": ["Machine Learning"],
    "NLP": ["Machine Learning"],
    "Feature Engineering": ["Pandas/NumPy"],
    "Pandas/NumPy": ["Python"],
    "Data Visualization": ["Pandas/NumPy"],
    "MLOps": ["Docker", "Git", "Machine Learning"],
    "Docker": ["Git"],
    "Cloud": ["Git"],
    "System Design": ["Data Structures & Algorithms", "Databases"],
    "REST APIs": ["Python"],
    "Web Development": ["REST APIs"],
    "Big Data (Spark)": ["SQL", "Python"],
    "Testing": ["OOP"],
    "Data Storytelling": ["Data Visualization"],
    "Power BI/Tableau": ["Excel"],
}

# extra keywords used to detect a skill in resume text (the skill name itself is always included)
ALIASES = {
    "Python": ["python"],
    "SQL": ["sql", "mysql", "postgresql", "postgres", "sqlite"],
    "Statistics": ["statistics", "statistical", "hypothesis testing", "regression analysis", "probability"],
    "Machine Learning": ["machine learning", "scikit-learn", "sklearn", "xgboost", "random forest", "classification model"],
    "Deep Learning": ["deep learning", "pytorch", "tensorflow", "keras", "cnn", "neural network"],
    "NLP": ["nlp", "natural language", "transformers", "bert", "text classification"],
    "Data Visualization": ["data visualization", "matplotlib", "seaborn", "plotly", "dashboard"],
    "Excel": ["excel", "spreadsheet", "pivot table"],
    "Power BI/Tableau": ["power bi", "tableau", "powerbi"],
    "Pandas/NumPy": ["pandas", "numpy"],
    "Data Structures & Algorithms": ["data structures", "algorithms", "dsa", "leetcode"],
    "Git": ["git", "github"],
    "Cloud": ["aws", "gcp", "azure", "cloud"],
    "Docker": ["docker", "containers", "kubernetes"],
    "MLOps": ["mlops", "mlflow", "model deployment", "ci/cd"],
    "System Design": ["system design", "scalable", "scalability", "microservices"],
    "Web Development": ["web development", "react", "html", "css", "javascript", "flask", "django", "streamlit"],
    "REST APIs": ["rest api", "rest apis", "fastapi", "api", "apis"],
    "Big Data (Spark)": ["spark", "pyspark", "hadoop", "big data"],
    "Feature Engineering": ["feature engineering", "feature selection"],
    "Data Storytelling": ["storytelling", "stakeholder", "insights", "business"],
    "OOP": ["oop", "object-oriented", "java", "c++"],
    "Databases": ["database", "dbms", "mongodb", "nosql"],
    "Testing": ["unit test", "pytest", "testing", "junit"],
}

PROJECT_CATALOG = [
    dict(title="Customer Churn Predictor", skills=["Python", "Pandas/NumPy", "Machine Learning", "Feature Engineering", "Statistics"], difficulty=2, careers=["Data Scientist", "ML Engineer"], desc="Predict churn on telecom data with feature engineering and model comparison."),
    dict(title="Sales Dashboard in Power BI", skills=["Power BI/Tableau", "SQL", "Data Visualization", "Excel", "Data Storytelling"], difficulty=1, careers=["Data Analyst"], desc="Interactive sales dashboard with KPIs and a one-page insight summary."),
    dict(title="SQL Analytics on a Retail Database", skills=["SQL", "Databases", "Excel", "Data Storytelling"], difficulty=1, careers=["Data Analyst", "Software Developer"], desc="Answer 15 business questions with joins, window functions and CTEs."),
    dict(title="Image Classifier with CNN", skills=["Deep Learning", "Python", "Machine Learning"], difficulty=2, careers=["Data Scientist", "ML Engineer"], desc="Train and evaluate a CNN with augmentation and error analysis."),
    dict(title="Sentiment Analysis API", skills=["NLP", "Machine Learning", "REST APIs", "Python"], difficulty=2, careers=["ML Engineer", "Data Scientist"], desc="Fine-tune a text classifier and expose it through FastAPI."),
    dict(title="End-to-End ML Pipeline with MLOps", skills=["MLOps", "Docker", "Git", "Machine Learning", "Cloud"], difficulty=3, careers=["ML Engineer"], desc="Versioned training pipeline with MLflow tracking and containerised serving."),
    dict(title="Spark ETL Pipeline", skills=["Big Data (Spark)", "SQL", "Python", "Cloud"], difficulty=3, careers=["Data Scientist", "ML Engineer", "Data Analyst"], desc="Batch ETL over a large public dataset using PySpark."),
    dict(title="Full-Stack Task Manager", skills=["Web Development", "REST APIs", "Databases", "Git", "Testing", "OOP"], difficulty=2, careers=["Software Developer"], desc="CRUD app with auth, REST backend, database and automated tests."),
    dict(title="Scalable URL Shortener", skills=["System Design", "REST APIs", "Databases", "Data Structures & Algorithms", "Docker"], difficulty=3, careers=["Software Developer", "ML Engineer"], desc="Design and implement a shortener with caching and a written design doc."),
    dict(title="Algorithm Visualizer", skills=["Data Structures & Algorithms", "OOP", "Web Development"], difficulty=2, careers=["Software Developer"], desc="Interactive visualiser for sorting and graph algorithms."),
    dict(title="A/B Testing Analysis", skills=["Statistics", "Python", "Pandas/NumPy", "Data Storytelling"], difficulty=2, careers=["Data Scientist", "Data Analyst"], desc="Analyse an experiment with hypothesis tests and a decision memo."),
    dict(title="RAG Question-Answering Chatbot", skills=["NLP", "Python", "REST APIs", "Deep Learning"], difficulty=3, careers=["ML Engineer", "Data Scientist"], desc="Retrieval-augmented chatbot over course notes with evaluation."),
    dict(title="Exploratory Data Analysis Report", skills=["Pandas/NumPy", "Data Visualization", "Statistics", "Python"], difficulty=1, careers=["Data Scientist", "Data Analyst"], desc="Clean, explore and visualise a messy public dataset."),
    dict(title="Model Deployment on Cloud", skills=["Cloud", "Docker", "REST APIs", "Machine Learning"], difficulty=2, careers=["ML Engineer"], desc="Deploy a trained model as a containerised cloud service."),
    dict(title="Unit-Tested Library Management System", skills=["OOP", "Testing", "Databases", "Git"], difficulty=1, careers=["Software Developer"], desc="Object-oriented design with a database layer and 80%+ test coverage."),
    dict(title="Time Series Forecasting", skills=["Statistics", "Machine Learning", "Python", "Data Visualization", "Feature Engineering"], difficulty=2, careers=["Data Scientist", "Data Analyst"], desc="Forecast demand with baselines, ARIMA and gradient boosting."),
]

CERT_POOL = ["Google Data Analytics", "AWS Cloud Practitioner", "Azure Fundamentals", "Coursera ML Specialization",
             "SAP Analytics Cloud", "Oracle SQL Associate", "Tableau Desktop Specialist", "TensorFlow Developer",
             "Microsoft Power BI (PL-300)", "Meta Front-End Developer"]
