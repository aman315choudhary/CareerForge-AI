# CareerForge AI: Career Intelligence & Digital Twin Platform

## Run
    pip install -r requirements.txt
    python generate_data.py     # 60 synthetic students -> students.json
    python validate.py          # 200-student validation -> results.json + figures/
    streamlit run app.py        # dashboard + chatbot

Chatbot: works offline out of the box. For open-ended questions paste a free Gemini or Groq API key in the sidebar
(Chatbot LLM expander) or set GEMINI_API_KEY / GROQ_API_KEY. The LLM only parses intent and phrases open answers;
all scores and twin updates are computed by code.

## Modules
- twin.py: Career Digital Twin (profile + update history)
- taxonomy.py: skills, career requirements, prerequisites, project catalog
- gap.py: skill gap analysis (Weighted Decision Matrix)
- roadmap.py: semester-wise roadmap (prerequisite ordering + hours budget)
- readiness.py: explainable readiness score + failure-mode analysis (Inverse Thinking)
- resume.py: resume intelligence; projects.py: project advisor
- ats.py: ATS-style resume-to-job matcher; ui.py: theme, cards and charts; chatbot.py: career assistant
- interview.py: mock interview question bank + rubric scoring; llm.py: free-tier Gemini/Groq client
- test_chatbot.py, test_chatbot2.py: conversation tests (python test_chatbot.py)

## What changed in v4
- Six Thinking Hats tab removed from the app (the framework stays in the paper as a design-review tool).
- Resume tab now has **ATS match to a job**: paste text, upload a PDF/DOCX/TXT, or use a sample job description (`samples/jd_*.txt`). Logic is in `ats.py`; validate with `python ats_validate.py`.
- New light interface (`ui.py`, `.streamlit/config.toml`) using the logo colours.


## Deploy on Streamlit Community Cloud

1. Push the contents of this project folder to a GitHub repository.
2. Open https://share.streamlit.io/ and sign in with GitHub.
3. Choose **Create app**, select the repository and branch, and set the main file path to `app.py`.
4. Deploy. The app uses `requirements.txt` to install dependencies.

The application starts in student mode and uses the included synthetic cohort data
for research mode. Uploaded resumes are processed in the active Streamlit session.
The optional Gemini/Groq chatbot can run offline; to enable an online provider,
add its API key through Streamlit secrets or enter it in the app sidebar.

Do not commit API keys, passwords, private resumes, or real student records.
