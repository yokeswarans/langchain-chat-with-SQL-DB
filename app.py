import html
import sqlite3
from contextlib import closing
from pathlib import Path

import streamlit as st

from langchain_community.agent_toolkits import create_sql_agent
from langchain_community.utilities import SQLDatabase
from langchain_classic.agents.agent_types import AgentType
from langchain_community.callbacks.streamlit import StreamlitCallbackHandler
from langchain_community.agent_toolkits import SQLDatabaseToolkit

from sqlalchemy import create_engine

from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

st.set_page_config(
    page_title= "Langchain: Chat with SQL DB",
    page_icon= "🦜",
    initial_sidebar_state="expanded",
)

## Settings
LOCALDB = "USE_LOCALDB"
DB_PATH = (Path(__file__).parent / "employee.db").absolute()
MAX_ROWS = 200   # most rows any single query may send to the LLM

INJECTION_WARNING = """
SQL agent can be vulnerable to prompt injection. Use a DB role with limited permissions.
"""

AVATARS = {"assistant": "🦜", "user": "🧑‍💼"}

EXAMPLE_QUESTIONS = [
    "📊 How many employees work in each domain?",
    "💰 Top 5 highest paid employees in Cybersecurity",
    "🏙️ Average salary of Data Science employees in Bangalore",
    "⏳ How many Leads have a 90-day notice period?",
]

# provider -> models to choose from (first one is the default; you can also type any other model name)
MODELS = {
    "Groq":   ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"],
    "OpenAI": ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4o"],
}


## Styling (translucent colours so it looks good in both light and dark theme)
st.markdown("""
<style>
@keyframes gradientShift { 0% {background-position: 0% 50%} 50% {background-position: 100% 50%} 100% {background-position: 0% 50%} }
@keyframes fadeUp { from {opacity: 0; transform: translateY(10px)} to {opacity: 1; transform: none} }
@keyframes float { 0%, 100% {transform: translateY(0)} 50% {transform: translateY(-7px)} }

.block-container { padding-top: 4rem; }
footer { visibility: hidden; }

/* ---------- hero banner ---------- */
.hero {
  position: relative; overflow: hidden; text-align: center; color: #fff;
  padding: 2rem 1.6rem 1.6rem; margin-bottom: 1.2rem; border-radius: 24px;
  background: linear-gradient(120deg, #4f46e5, #7c3aed, #db2777, #f59e0b, #4f46e5);
  background-size: 300% 300%; animation: gradientShift 14s ease infinite;
  box-shadow: 0 18px 45px -14px rgba(124, 58, 237, .6);
}
.hero::after {
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background: radial-gradient(circle at 15% 0%, rgba(255,255,255,.28), transparent 45%);
}
.hero-emoji { font-size: 3rem; display: inline-block; animation: float 3.5s ease-in-out infinite; }
.hero h1 { color: #fff !important; font-size: 2.1rem; font-weight: 800; letter-spacing: -.02em; margin: .2rem 0 .4rem; padding: 0; }
.hero p { color: rgba(255,255,255,.92); font-size: 1.02rem; max-width: 560px; margin: 0 auto 1rem; }
.badges { display: flex; flex-wrap: wrap; gap: .5rem; justify-content: center; position: relative; z-index: 1; }
.badges span {
  padding: .28rem .85rem; border-radius: 999px; font-size: .82rem; font-weight: 600;
  background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.38); backdrop-filter: blur(6px);
}

/* ---------- stat cards ---------- */
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: .8rem; margin-bottom: 1.4rem; }
@media (max-width: 640px) { .stats { grid-template-columns: repeat(2, 1fr); } }
.stat {
  text-align: center; padding: 1rem .6rem; border-radius: 18px;
  background: rgba(124, 58, 237, .07); border: 1px solid rgba(124, 58, 237, .22);
  transition: transform .25s, box-shadow .25s; animation: fadeUp .5s ease both;
}
.stat:nth-child(2) { animation-delay: .08s } .stat:nth-child(3) { animation-delay: .16s } .stat:nth-child(4) { animation-delay: .24s }
.stat:hover { transform: translateY(-4px); box-shadow: 0 12px 28px -10px rgba(124, 58, 237, .5); }
.stat .icon { font-size: 1.5rem; }
.stat .value {
  font-size: 1.45rem; font-weight: 800; color: transparent;
  background: linear-gradient(90deg, #7c3aed, #db2777); -webkit-background-clip: text; background-clip: text;
}
.stat .label { font-size: .74rem; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; opacity: .7; }

/* ---------- getting-started steps ---------- */
.steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: .8rem; margin-top: .8rem; }
.step { text-align: center; padding: 1rem .7rem; border-radius: 16px; border: 1px dashed rgba(124, 58, 237, .45); animation: fadeUp .5s ease both; }
.step b { display: block; font-size: 1.5rem; margin-bottom: .2rem; }
.section-label { font-weight: 700; font-size: .95rem; margin: .2rem 0 .5rem; opacity: .85; }

/* ---------- chat ---------- */
[data-testid="stChatMessage"] {
  border-radius: 18px; padding: .9rem 1rem; margin-bottom: .6rem;
  background: rgba(128, 128, 128, .05); border: 1px solid rgba(128, 128, 128, .18);
  animation: fadeUp .35s ease both;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
  background: linear-gradient(120deg, rgba(79, 70, 229, .11), rgba(219, 39, 119, .08));
  border-color: rgba(124, 58, 237, .32);
}
[data-testid="stChatInput"] > div { border-radius: 16px !important; border: 1px solid rgba(124, 58, 237, .4) !important; transition: box-shadow .2s; }
[data-testid="stChatInput"] > div:focus-within { box-shadow: 0 0 0 3px rgba(124, 58, 237, .25); }

/* ---------- buttons ---------- */
.stButton > button { border-radius: 14px; border: 1px solid rgba(124, 58, 237, .3); transition: all .2s ease; }
.stButton > button:hover {
  color: #7c3aed; border-color: #7c3aed; transform: translateY(-2px);
  box-shadow: 0 8px 20px -8px rgba(124, 58, 237, .55);
}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] { background: linear-gradient(180deg, rgba(79, 70, 229, .11) 0%, rgba(219, 39, 119, .06) 100%); }
.sidebar-brand {
  font-size: 1.4rem; font-weight: 800; color: transparent; margin-bottom: .3rem;
  background: linear-gradient(90deg, #4f46e5, #db2777); -webkit-background-clip: text; background-clip: text;
}
.sidebar-footer { font-size: .78rem; opacity: .6; text-align: center; margin-top: 1.2rem; }
</style>
""", unsafe_allow_html=True)


## Sidebar: database + LLM settings
with st.sidebar:
    st.markdown('<div class="sidebar-brand">🦜 SQL Chat</div>', unsafe_allow_html=True)
    st.caption("Talk to your database in plain English")

    # radio option  use sqlit3
    st.markdown("##### 🗄️ Database")
    radio_opt = ["Use SQLite 3 Database - employee.db"]
    selected_opt = st.radio(label="Choose the DB which you want to chat", options=radio_opt)

    if radio_opt.index(selected_opt) == 0:
        db_uri = LOCALDB

    # llm provider option: groq or openai
    st.markdown("##### 🧠 Language model")
    provider = st.radio(label="Choose the LLM provider", options=["Groq", "OpenAI"], horizontal=True)
    model_name = st.selectbox(label="Choose the model", options=MODELS[provider], accept_new_options=True)
    api_key = st.text_input(label=f"{provider} API Key", type="password")

    st.divider()
    clear_slot = st.container()   # "Clear message history" button goes here once the app is ready
    st.warning(INJECTION_WARNING, icon="⚠️")
    st.markdown('<div class="sidebar-footer">Built with 🦜 LangChain · Streamlit · SQLite</div>', unsafe_allow_html=True)


## Hero banner
st.markdown(f"""
<div class="hero">
<div class="hero-emoji">🦜</div>
<h1>Langchain: Chat with SQL DB</h1>
<p>Ask anything about your company's employees in plain English. The AI writes the SQL, runs it, and explains the answer.</p>
<div class="badges">
<span>⚡ {html.escape(provider)} · {html.escape(str(model_name))}</span>
<span>🔒 Read-only</span>
<span>🛡️ Max {MAX_ROWS} rows / query</span>
</div>
</div>
""", unsafe_allow_html=True)


## Live stats from the database
if not DB_PATH.exists():
    st.error("`employee.db` not found. Run `python sqlite.py` first to create it.", icon="🗄️")
    st.stop()


@st.cache_data(ttl="1h")
def get_db_stats():
    with closing(sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)) as conn:
        return conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT DOMAIN), COUNT(DISTINCT CITY), AVG(SALARY) FROM EMPLOYEES"
        ).fetchone()


total, domains, cities, avg_salary = get_db_stats()
st.markdown(f"""
<div class="stats">
<div class="stat"><div class="icon">👥</div><div class="value">{total:,}</div><div class="label">Employees</div></div>
<div class="stat"><div class="icon">🧩</div><div class="value">{domains}</div><div class="label">Domains</div></div>
<div class="stat"><div class="icon">🏙️</div><div class="value">{cities}</div><div class="label">Cities</div></div>
<div class="stat"><div class="icon">💰</div><div class="value">₹{avg_salary / 1e5:.1f} L</div><div class="label">Avg salary</div></div>
</div>
""", unsafe_allow_html=True)


if not api_key:
    st.info(f"Please add the {provider} API key in the sidebar to start chatting", icon="🔑")
    st.markdown("""
<div class="steps">
<div class="step"><b>1️⃣</b>Pick Groq or OpenAI in the sidebar</div>
<div class="step"><b>2️⃣</b>Paste your API key</div>
<div class="step"><b>3️⃣</b>Ask a question about the employees</div>
</div>
""", unsafe_allow_html=True)
    st.stop()

#llm models

if provider == "Groq":
    llm = ChatGroq(groq_api_key=api_key, model_name=model_name, streaming=True)
else:
    llm = ChatOpenAI(api_key=api_key, model=model_name, streaming=True)


class LimitedSQLDatabase(SQLDatabase):
    """SQLDatabase that never sends more than MAX_ROWS rows to the LLM, so one query
    without a filter or LIMIT can't overflow the model's context window."""

    def _execute(self, command, fetch="all", **kwargs):
        result = super()._execute(command, fetch, **kwargs)
        if fetch != "all":
            self._total_rows = None
            return result
        self._total_rows = len(result)
        return result[:MAX_ROWS]

    def run(self, command, fetch="all", include_columns=False, **kwargs):
        output = super().run(command, fetch, include_columns, **kwargs)
        total = getattr(self, "_total_rows", None)
        if total and total > MAX_ROWS:
            output += (
                f"\n\nNOTE: this query matched {total:,} rows but only the first {MAX_ROWS} are shown. "
                "Tell the user the result was cut off, and use COUNT / GROUP BY or a narrower filter instead."
            )
        return output


@st.cache_resource(ttl="1h")
def configure_db(db_uri):
    if db_uri == LOCALDB:
        print(DB_PATH)

        # open read-only so the LLM can never modify or delete data
        creator = lambda: sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)
        return LimitedSQLDatabase(create_engine("sqlite:///", creator=creator))


db = configure_db(db_uri)


tool_kit = SQLDatabaseToolkit(db=db, llm=llm)

agent = create_sql_agent(
    llm=llm,
    toolkit=tool_kit,
    verbose=True,
    agent_type="tool-calling",   # gpt-oss calls tools natively; the old ZERO_SHOT_REACT text format makes Groq reject its replies
    agent_executor_kwargs={"handle_parsing_errors": True},   # must go here: plain kwargs are passed to the inner agent and ignored
)


## Chat
clear_clicked = clear_slot.button("🧹 Clear message history", width="stretch")

if "messages" not in st.session_state or clear_clicked:
    st.session_state["messages"] = [{"role": "assistant", "content": "How can I help you? Pick an example below or type your own question. 👇"}]


def ask_example(question):
    st.session_state["pending_question"] = question.split(" ", 1)[1]   # drop the emoji


# read the question first (typed, or an example clicked on the previous run),
# so the example buttons can disappear as soon as the first question is asked
user_query = st.chat_input(placeholder="Ask anything from the database...") or st.session_state.pop("pending_question", None)

# example questions: shown only until the first question is asked
if len(st.session_state.messages) == 1 and not user_query:
    st.markdown('<p class="section-label">✨ Try asking</p>', unsafe_allow_html=True)
    cols = st.columns(2)
    for i, question in enumerate(EXAMPLE_QUESTIONS):
        cols[i % 2].button(question, key=f"example_{i}", width="stretch", on_click=ask_example, args=(question,))


for msg in st.session_state.messages:
    st.chat_message(msg["role"], avatar=AVATARS[msg["role"]]).write(msg["content"])


if user_query:
    st.session_state.messages.append({"role": "user", "content": user_query})
    st.chat_message("user", avatar=AVATARS["user"]).write(user_query)

    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        streamlit_callback = StreamlitCallbackHandler(st.container())
        try:
            response = agent.invoke({"input": user_query}, {"callbacks": [streamlit_callback]})["output"]
        except Exception as e:
            response = f"Sorry, something went wrong: {e}"

        st.session_state.messages.append({"role": "assistant", "content": response})
        st.write(response)
