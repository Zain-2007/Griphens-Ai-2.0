import sqlite3
from secrets import token_urlsafe

import streamlit as st

from license_sahulat.admin_ui import panel
from license_sahulat.dataset import DatasetError, ROOT, input_paths
from license_sahulat.security import MAX_QUERY, mask
from license_sahulat.service import SearchService

st.set_page_config(page_title="License Sahulat · GRIPHENS AI 2.0", page_icon="🔥", layout="centered")


@st.cache_resource
def get_service():
    return SearchService()


def show_answer(answer):
    if answer.parts:
        for part in answer.parts:
            show_answer(part)
        return
    if answer.warning:
        st.warning(answer.warning)
    st.text(answer.text)
    for position, evidence in enumerate(answer.sources):
        record = evidence.record
        relevance = f" · relevance {evidence.score:.2f}" if evidence.score is not None else ""
        with st.expander(f"{record.id} · {record.authority}{relevance}", expanded=position == 0):
            st.text(record.title)
            if position:
                st.text(record.text)
            st.caption(f"{record.last_updated} · {record.language} · {record.jurisdiction.title()}")
            st.link_button("Open cited source", record.source_url)
    if answer.conflicts:
        st.caption("Conflicting passages")
    for evidence in answer.conflicts:
        record = evidence.record
        treatment = "Historical · " if record.historical else ""
        with st.expander(f"{treatment}{record.id} · {record.authority} · {record.last_updated}"):
            st.text(record.title)
            st.text(record.text)
            st.caption(f"{record.language} · {record.jurisdiction.title()}")
            st.link_button("Open conflicting source", record.source_url)
    if answer.sources:
        st.caption(f"Dataset {answer.version}")


st.html(ROOT / "styles.css")
service = get_service()
st.session_state.setdefault("client_id", token_urlsafe(18))
page = st.sidebar.radio("Navigation", ("Licence guide", "Admin"), label_visibility="collapsed")
with st.container(key="masthead"):
    st.markdown("GRIPHENS AI 2.0")
    st.title("License Sahulat")
    st.caption("Your driving licence guide for Punjab, Pakistan")
try:
    dataset_path, _ = input_paths()
    with st.spinner("Loading the licence index…"):
        index = service.versions.current(dataset_path)
except FileNotFoundError:
    st.info("Licence guidance will be available when the organizer’s dataset is loaded.")
    st.stop()
except DatasetError as exc:
    st.error(str(exc))
    st.stop()
except (OSError, sqlite3.Error):
    st.error("The dataset could not be read.")
    st.stop()

if page == "Admin":
    panel(service, index, st.session_state.client_id)
    st.stop()
if st.session_state.get("dataset_checksum") != index.dataset.checksum:
    st.session_state.dataset_checksum = index.dataset.checksum
    st.session_state.messages = []
    st.session_state.topic = ""
st.session_state.setdefault("messages", [])
st.session_state.setdefault("topic", "")
col_one, col_two = st.columns(2, vertical_alignment="center")
col_one.caption(f"Dataset {index.dataset.version}")
if index.worker is None:
    col_one.caption("Keyword search")
if col_two.button("New conversation", width="stretch"):
    st.session_state.messages = []
    st.session_state.topic = ""
    st.rerun()
prompt = None
if not st.session_state.messages:
    st.write("Ask in English, اردو or Roman Urdu.")
    examples = ("Learner permit documents?", "Licence banwane ki umar?", "لائسنس کی تجدید کیسے کریں؟")
    for column, example in zip(st.columns(3), examples):
        if column.button(example, width="stretch"):
            prompt = example

for question, answer in st.session_state.messages:
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant"):
        show_answer(answer)

entered = st.chat_input("Ask about a Punjab driving licence", max_chars=MAX_QUERY)
prompt = entered or prompt
if prompt is not None:
    wait = service.chat_limit.allow(st.session_state.client_id)
    if wait:
        service.versions.event("chat_limited")
        st.warning(f"Too many requests. Try again in {wait} seconds.")
        st.stop()
    with st.spinner("Searching the official dataset…"):
        answer = index.answer(prompt, st.session_state.topic)
    if answer.status in {"input", "markup", "injection", "personal", "region"}:
        service.versions.event("input_declined")
    st.session_state.topic = answer.topic
    question = mask(prompt[:MAX_QUERY]) if answer.status not in {"input", "markup", "injection"} else "Request declined"
    st.session_state.messages = (st.session_state.messages + [(question, answer)])[-12:]
    st.rerun()
