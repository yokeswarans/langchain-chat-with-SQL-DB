# 🦜 LangChain: Chat with SQL DB

Ask questions about a company's employee database in **plain English**. A LangChain SQL agent turns your question into SQL, runs it on a SQLite database of **100,000 realistic employees**, and explains the answer in a Streamlit chat app.

> *"Average salary of Data Science employees in Bangalore?"* → the agent finds the table, writes the `SELECT … AVG(SALARY) … WHERE …` query, runs it, and replies with the answer.

---

## 📸 Screenshots

**Start page:** live database stats and a getting-started guide

![Start page](Images/pic1.png)

**Chatting with the database:** the agent shows each SQL step it runs, then answers

![Chat with the database](Images/pic2.png)

---

## ✨ Features

- **Natural-language → SQL** with a LangChain SQL agent (`tool-calling` mode)
- **Two LLM providers**: switch between **Groq** and **OpenAI** from the sidebar, and pick or type any model
- **100,000 realistic employees**: real Indian names (Faker), salaries in INR, consistent age / experience / designation
- **Polished UI**: animated gradient header, live database stats, clickable example questions, chat avatars, and styling that works in light and dark theme
- **Live agent steps**: see each SQL query the agent runs while it thinks
- **Safe by default**:
  - The database is opened **read-only**, so the LLM can't modify or delete data
  - Each query sends **at most 200 rows** to the LLM, so a query without a filter can't overflow the model's context window

---

## 🗂️ Project structure

```
langchain-chat-with-SQL-DB/
├── app.py          # Streamlit chat app (LLM + SQL agent + UI)
├── sqlite.py       # Generates employee.db with 100,000 employees
├── employee.db     # SQLite database (created by sqlite.py)
├── Images/         # Screenshots used in this README
└── README.md
```

---

## 🧾 Database schema

Table **`EMPLOYEES`** (100,000 rows):

| Column | Type | Example | Notes |
|---|---|---|---|
| `EMP_ID` | INT (PK) | 100001 | Sequential |
| `NAME` | VARCHAR | Janani Kaul | Real Indian names via Faker |
| `AGE` | INT | 29 | 21–60, mostly 23–35 |
| `GENDER` | VARCHAR | Female | |
| `DOMAIN` | VARCHAR | Data Science | 19 domains: Backend, Frontend, Full Stack, Data Science, Machine Learning, Data Engineering, Cloud, DevOps, Cybersecurity, Mobile, QA, UI/UX Design, Product Management, IT Support, Customer Support, HR, Finance, Sales, Marketing |
| `DESIGNATION` | VARCHAR | Lead | Intern → Associate → Senior Associate → Lead → Manager → Senior Manager → Director |
| `EXPERIENCE_YEARS` | INT | 7 | Always fits the person's age |
| `SALARY` | INT | 1697000 | **INR per year**, based on designation, domain, city and experience |
| `NOTICE_PERIOD_DAYS` | INT | 60 | 0 / 15 / 30 / 60 / 90 / 120, longer for senior roles |
| `CITY` | VARCHAR | Bangalore | 11 Indian tech cities |
| `JOINING_DATE` | DATE | 2023-12-04 | Fits the person's experience |
| `EMAIL` | VARCHAR | janani.kaul@company.com | Unique |
| `PERFORMANCE_RATING` | INT | 4 | 1–5, mostly 3–4 |

The company is pyramid-shaped like a real one: about 44% Associates and fewer than 1% Directors.

---

## 🚀 Getting started

### 1. Create the environment

```bash
conda create -n langchain python=3.11 -y
conda activate langchain

pip install streamlit langchain langchain-community langchain-classic langchain-groq langchain-openai sqlalchemy faker
```

### 2. Create the database

```bash
python sqlite.py
```

This creates `employee.db` with 100,000 employees in a few seconds. It uses a fixed random seed, so you get the **same data on every run**, and it's safe to re-run because it drops and recreates the table.

### 3. Run the app

```bash
streamlit run app.py
```

The app opens at http://localhost:8501.

### 4. Add your API key

In the sidebar, choose **Groq** or **OpenAI**, pick a model, and paste your key:

| Provider | Get a key | Default model |
|---|---|---|
| Groq | https://console.groq.com/keys | `openai/gpt-oss-120b` |
| OpenAI | https://platform.openai.com/api-keys | `gpt-4o-mini` |

The key is used only for the current browser session and is never saved to disk.

---

## 💬 Example questions

- How many employees work in each domain?
- Top 5 highest paid employees in Cybersecurity
- Average salary of Data Science employees in Bangalore
- How many Leads have a 90-day notice period?
- List all interns in Hyderabad with their salary
- Which city has the highest average salary for Managers?
- How many employees joined in 2024?

---

## ⚙️ How it works

```
You ──► Streamlit chat ──► LangChain SQL agent ──► LLM (Groq / OpenAI)
                                   │                      │
                                   │◄── picks a tool ─────┘
                                   ▼
            sql_db_list_tables / sql_db_schema / sql_db_query_checker / sql_db_query
                                   │
                                   ▼
                     employee.db (read-only, ≤ 200 rows per query)
```

1. The agent lists the tables and reads the `EMPLOYEES` schema.
2. The LLM writes a SQL query, checks it, and runs it.
3. The rows go back to the LLM, which writes the final answer.
4. Every step is shown live in the chat.

---

## 🛠️ Customisation

| What | Where |
|---|---|
| Number of employees | `NUM_EMPLOYEES` in `sqlite.py` |
| Domains, cities, salary bands, notice periods | Lookup tables at the top of `sqlite.py` |
| Max rows sent to the LLM per query | `MAX_ROWS` in `app.py` |
| Models listed in the sidebar | `MODELS` in `app.py` |
| Example question buttons | `EXAMPLE_QUESTIONS` in `app.py` |
| Colours and animations | The `<style>` block in `app.py` |

---

## 🧯 Troubleshooting

| Error | Cause / fix |
|---|---|
| `employee.db not found` | Run `python sqlite.py` first. |
| `Error code: 401 … Invalid API Key` | Wrong key, or a key for the other provider. Check the provider selected in the sidebar. |
| `Error code: 429` / quota exceeded | The free tier or credits ran out. Switch provider or add billing. |
| `model … does not exist` / not found | The model was renamed or retired. Type a current model name into the model box. |
| `maximum context length` | Shouldn't happen anymore because of the 200-row cap. If it does, lower `MAX_ROWS`. |
| Only 10 rows returned | LangChain's SQL agent limits results to 10 by default unless you ask for a number, e.g. *"list all 19 domains"*. |
| `ImportError` from `langchain.agents` / `langchain.sql_database` | Old LangChain 0.x imports. This project uses the LangChain 1.x paths (`langchain_community`, `langchain_classic`). |

---

## ⚠️ Security note

SQL agents can be vulnerable to **prompt injection**: a crafted question could try to make the LLM run unintended queries. This app reduces the risk by opening the database **read-only** and capping the rows returned. For a real database, connect with a user that has **SELECT-only** permissions on the tables you want to expose.

---

## 🧰 Tech stack

[Streamlit](https://streamlit.io) · [LangChain](https://python.langchain.com) · [Groq](https://groq.com) · [OpenAI](https://openai.com) · SQLite · SQLAlchemy · [Faker](https://faker.readthedocs.io)
