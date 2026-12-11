from collections import Counter
import sqlite3

import streamlit as st

from .dataset import DatasetError, FIELDS, ROOT, UPLOAD_LIMIT, read_bytes
from .embeddings import EmbeddingError
from .security import mask


def panel(service, index, client):
    admin = service.admin
    token = st.session_state.get("admin_token", "")
    st.header("Knowledge base administration")
    if not admin.authorized(client, token):
        st.session_state.pop("admin_token", None)
        if not admin.configured:
            st.info("Admin access is unavailable until the operator configures a password.")
            return
        with st.form("login", clear_on_submit=True):
            password = st.text_input("Admin password", type="password", max_chars=72)
            submitted = st.form_submit_button("Sign in")
        if submitted:
            token, wait = admin.login(client, password)
            if token:
                st.session_state.admin_token = token
                st.rerun()
            if wait:
                st.warning(f"Too many sign-in attempts. Try again in {wait} seconds.")
            else:
                st.error("Sign-in failed.")
        return
    if st.button("Sign out"):
        admin.logout(client, token)
        st.session_state.pop("admin_token", None)
        st.rerun()

    history, audit, events, metrics = admin.monitoring(client, token, index.dataset.checksum)
    if notice := st.session_state.pop("admin_notice", ""):
        st.success(notice)
    records = index.records
    quarantined = sum(bool(record.quarantine) for record in records)
    stats = st.columns(4)
    stats[0].metric("Records", len(records))
    stats[1].metric("Quarantined", quarantined)
    stats[2].metric("Non-quarantined", len(records) - quarantined)
    stats[3].metric("Conflict groups", len(index.conflicts.disagreements))
    st.caption(f"Active version {index.dataset.version} · {index.dataset.encoding}")
    st.code(index.dataset.checksum, language=None)
    browse, edit, update, monitoring = st.tabs(("Browse", "Edit records", "Manage versions", "Monitoring"))

    def apply(action):
        try:
            result = action()
        except DatasetError as exc:
            service.versions.event("update_failed")
            st.error(str(exc))
        except (EmbeddingError, OSError, sqlite3.Error, PermissionError):
            service.versions.event("update_failed")
            st.error("The operation could not complete. The active version is still available.")
        else:
            if isinstance(result, dict):
                st.session_state.admin_notice = (
                    f"Version updated. Added {len(result['added'])}, modified {len(result['modified'])}, "
                    f"removed {len(result['removed'])}."
                )
            else:
                st.session_state.admin_notice = "Index rebuilt."
            st.rerun()

    with browse:
        first, second = st.columns(2)
        first.write(dict(Counter(record.language for record in records)))
        second.write(dict(Counter(record.authority for record in records)))
        search = st.text_input("Find by record ID or title", max_chars=100).casefold()
        found = [record for record in records if not search or search in f"{record.id} {record.title}".casefold()]
        st.dataframe([
            {"ID": record.id, "Title": mask(record.title), "Language": record.language,
             "Jurisdiction": record.jurisdiction, "Source authority": record.authority,
             "Status": record.quarantine or ("Historical" if record.historical else "Available")}
            for record in found
        ], hide_index=True)
        if found:
            selected = st.selectbox("Inspect record", [record.id for record in found])
            record = index.by_id[selected]
            st.text(mask(record.text))
            if not record.quarantine:
                st.link_button("Open record source", record.source_url)
        with st.expander("Comparable official and published claims"):
            st.dataframe([
                {"Type": key[1], "Scope": key[0], "Record IDs": ", ".join(records_by_id)}
                for key, records_by_id in sorted(index.conflicts.disagreements.items(), key=lambda item: repr(item[0]))
            ], hide_index=True)
    with edit:
        st.caption("Use organizer-provided material for changes to competition records.")
        add = st.radio("Record action", ("Edit", "Add"), horizontal=True) == "Add"
        record_id = None if add else st.selectbox("Select a record", sorted(index.by_id))
        original = index.by_id.get(record_id)
        if original and original.quarantine:
            st.info("This record is quarantined. Replace it through a validated CSV when the organizer provides a correction.")
        else:
            defaults = {field: getattr(original, field) if original else "" for field in FIELDS}
            with st.form(f"record_{record_id or 'new'}"):
                key = st.text_input("Record ID", defaults["id"], max_chars=32, disabled=not add)
                title = st.text_input("Title", defaults["title"], max_chars=300)
                text = st.text_area("Original passage", defaults["text"], max_chars=12_000)
                source = st.text_input("Source URL", defaults["source_url"], max_chars=2000)
                date = st.text_input("Last updated (YYYY-MM-DD)", defaults["last_updated"], max_chars=10)
                languages = ("en", "ur", "roman_ur")
                language = st.selectbox("Language", languages,
                                        index=languages.index(defaults["language"]) if original else 0)
                if st.form_submit_button("Save and reindex"):
                    values = dict(zip(FIELDS, (key, title, text, source, date, language)))
                    apply(lambda: admin.edit(client, token, index, values, add=add))
    with update:
        incoming = st.file_uploader("Upload organizer CSV", type=["csv"], accept_multiple_files=False)
        if incoming is not None and incoming.size <= UPLOAD_LIMIT:
            raw = incoming.getvalue()
            try:
                candidate, changes = admin.preview(client, token, raw)
            except DatasetError as exc:
                st.error(str(exc))
            else:
                st.text(f"{len(candidate.records)} rows · SHA-256 {candidate.checksum}")
                for warning in candidate.warnings:
                    st.warning(warning)
                st.write({kind: len(ids) for kind, ids in changes.items()})
                for kind, ids in changes.items():
                    if ids:
                        with st.expander(f"{kind.capitalize()} records"):
                            st.text(", ".join(ids))
                if st.button("Activate this upload"):
                    apply(lambda: admin.upload(client, token, raw, index.dataset.checksum))
        elif incoming is not None:
            st.error("CSV exceeds the 2 MiB upload limit.")

        local_v2 = ROOT / "license_kb_v2.csv"
        local_path = local_v2 if local_v2.is_file() else ROOT / "license_kb.csv"
        if local_path.is_file() and st.button(f"Activate local {local_path.name}"):
            apply(lambda: admin.upload(client, token, read_bytes(local_path), index.dataset.checksum))
        if st.button("Rebuild active index"):
            apply(lambda: admin.reindex(client, token, index.dataset.checksum))
        earlier = {version.checksum: f"{version.checksum[:12]} · {version.origin} · {version.recorded_at} UTC"
                   for version in history if version.checksum != index.dataset.checksum}
        if earlier:
            rollback = st.selectbox("Select previous version", list(earlier), format_func=earlier.__getitem__)
            if st.button("Restore selected version"):
                apply(lambda: admin.rollback(client, token, rollback, index.dataset.checksum))
    with monitoring:
        st.subheader("Evaluation results")
        if not metrics:
            st.caption("Run the evaluation command to add retrieval metrics for the active version.")
        else:
            st.dataframe(metrics, hide_index=True)
        st.subheader("Security events")
        st.write(events)
        st.subheader("Version audit")
        st.dataframe([
            dict(zip(("Time (UTC)", "Action", "Dataset", "Added", "Modified", "Removed"), row))
            for row in audit
        ], hide_index=True)
