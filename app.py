import streamlit as st

from license_sahulat.dataset import DatasetError, ROOT, input_paths, parse_dataset, read_bytes
from license_sahulat.retrieval import Index
from license_sahulat.security import MAX_QUERY, mask

st.set_page_config(page_title="License Sahulat · GRIPHENS AI 2.0", page_icon="🔥", layout="centered")


@st.cache_resource(show_spinner=False)
def load_index(raw):
    return Index(parse_dataset(raw))


def show_answer(answer):
    if answer.warning:
        st.warning(answer.warning)
    st.text(answer.text)
    for position, evidence in enumerate(answer.sources):
        record = evidence.record
        with st.expander(f"{record.id} · {record.authority} · relevance {evidence.score:.2f}", expanded=position == 0):
            st.text(record.title)
            if position:
                st.text(record.text)
            st.caption(f"{record.last_updated} · {record.language} · {record.jurisdiction.title()}")
            st.link_button("Open cited source", record.source_url)
    if answer.sources:
        st.caption(f"Dataset {answer.version}")


st.html(ROOT / "styles.css")
with st.container(key="masthead"):
    st.markdown("GRIPHENS AI 2.0")
    st.title("License Sahulat")
    st.caption("Your driving licence guide for Punjab, Pakistan")
try:
    dataset_path, _ = input_paths()
    index = load_index(read_bytes(dataset_path))
except FileNotFoundError:
    st.info("Licence guidance will be available when the organizer’s dataset is loaded.")
    st.stop()
except DatasetError as exc:
    st.error(str(exc))
    st.stop()
except OSError:
    st.error("The dataset could not be read.")
    st.stop()

st.session_state.setdefault("messages", [])
st.session_state.setdefault("topic", "")
col_one, col_two = st.columns(2, vertical_alignment="center")
dataset_origin = " · Organizer PDF recovery" if dataset_path.parent != ROOT else ""
col_one.caption(f"Dataset {index.dataset.version}{dataset_origin}")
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
    with st.spinner("Searching the official dataset…"):
        answer = index.answer(prompt, st.session_state.topic)
    st.session_state.topic = answer.topic
    question = mask(prompt[:MAX_QUERY]) if answer.status not in {"input", "markup", "injection"} else "Request declined"
    st.session_state.messages = (st.session_state.messages + [(question, answer)])[-12:]
    st.rerun()
