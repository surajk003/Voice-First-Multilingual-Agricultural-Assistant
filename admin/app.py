"""Admin console + quality dashboard (Streamlit, v1). Talks to the API with an RBAC token.

    streamlit run admin/app.py      (API_URL defaults to http://localhost:8000)

Streamlit was chosen over React/Next.js for v1 to keep the console in Python; the API is UI-agnostic, so a React front end
can replace this file later. NOTE: not exercised in a browser in CI; API behaviour behind it is tested.
"""
import json
import os

import httpx
import pandas as pd
import streamlit as st

API = os.environ.get("API_URL", "http://localhost:8000")
st.set_page_config(page_title="Agri Assistant Admin", layout="wide")

token = st.sidebar.text_input("Access token (X-Admin-Token)", type="password")
H = {"X-Admin-Token": token}


def call(method: str, path: str, **kw):
    r = httpx.request(method, f"{API}{path}", headers=H, timeout=30, **kw)
    if r.status_code in (401, 403):
        st.error(f"{r.status_code}: {r.json().get('detail')}")
        return None
    r.raise_for_status()
    return r.json()


st.title("Voice-First Agricultural Assistant: Admin")
if not token:
    st.info("Enter a token. Roles: admin (everything), reviewer (docs read, review, metrics), analyst (docs read, metrics).")
    st.stop()

t_docs, t_gloss, t_review, t_quality, t_usage = st.tabs(["Documents", "Glossary", "Review queue", "Quality (eval)", "Usage"])

with t_docs:
    docs = call("GET", "/admin/documents") or []
    st.dataframe(pd.DataFrame(docs), use_container_width=True)
    st.caption("Only `approved` content is retrievable in production. `sample` = placeholder, never verified.")
    c1, c2, c3 = st.columns(3)
    name = c1.selectbox("Document", [d["file"] for d in docs] or [""])
    status = c2.selectbox("Set status", ["approved", "rejected", "pending"])
    if c3.button("Apply") and name:
        st.write(call("POST", f"/admin/documents/{name}/approval", json={"status": status}))
    with st.expander("Upload new document (stored as pending)"):
        meta = {k: st.text_input(k, v) for k, v in {"source": "", "publisher": "", "crop": "none", "state": "all", "language": "hi",
                                                    "season": "all", "publication_date": "", "version": "1", "licence": ""}.items()}
        up = st.file_uploader("Markdown/text file", type=["md", "txt"])
        if up and st.button("Upload"):
            st.write(call("POST", "/admin/documents", json={"name": up.name, "content": up.read().decode("utf-8"), "meta": meta}))

with t_gloss:
    g = call("GET", "/admin/glossary") or {"terms": []}
    st.dataframe(pd.DataFrame(g["terms"]), use_container_width=True)
    with st.form("term"):
        cols = st.columns(4)
        typ, en, hi, mr = (cols[0].text_input("type"), cols[1].text_input("en"), cols[2].text_input("hi"), cols[3].text_input("mr"))
        if st.form_submit_button("Add / replace term"):
            st.write(call("POST", "/admin/glossary", json={"type": typ, "en": en, "hi": hi, "mr": mr}))

with t_review:
    rows = call("GET", "/admin/interactions", params={"review_status": "needs_review"}) or []
    st.write(f"{len(rows)} conversations need review (refusals, low confidence, thumbs-down)")
    for r in rows:
        with st.expander(f"#{r['id']} [{r['action']}/{r['reason']}] {r['transcript'][:70]}"):
            st.write("**Question:**", r["transcript"])
            st.write("**Reply:**", r["answer"], "| sources:", r["sources"], "| feedback:", r["feedback"])
            corrected = st.text_area("Correct answer (optional)", key=f"c{r['id']}")
            promote = st.selectbox("Promote to eval set as", ["(don't)", "ANSWER", "REFUSE", "ASK_TO_REPEAT"], key=f"p{r['id']}")
            if st.button("Save review", key=f"s{r['id']}"):
                st.write(call("POST", f"/admin/interactions/{r['id']}/review",
                              json={"corrected_answer": corrected or None, "promote_expected_action": None if promote.startswith("(") else promote}))

with t_quality:
    res = call("GET", "/admin/eval-results")
    if res:
        e = res["end_to_end"]
        a, b, c = st.columns(3)
        a.metric("Correct refusal", f"{e['correct_refusal']:.0%}", help="target >= 90%")
        b.metric("Faithfulness (lexical proxy)", f"{e['faithfulness']:.0%}", help="target >= 90%")
        r0 = next((r for r in res["retrieval"] if "recall@5" in r), None)
        c.metric("Recall@5", f"{r0['recall@5']:.0%}" if r0 else "n/a", help="target >= 85%")
        st.caption("Mock components + placeholder KB: see docs/evaluation_report.md before reading these numbers.")
        st.bar_chart(pd.DataFrame({k: v[0] for k, v in e["accuracy_by_category"].items()}, index=["accuracy"]).T)
        st.json(e["failures"])

with t_usage:
    s = call("GET", "/admin/summary") or {}
    if s.get("interactions"):
        a, b, c, d = st.columns(4)
        a.metric("Interactions", s["interactions"])
        b.metric("Fallback rate", f"{s['fallback_rate']:.0%}")
        c.metric("Latency p50 / p95 (ms)", f"{s['latency_ms_p50']:.0f} / {s['latency_ms_p95']:.0f}")
        d.metric("Thumbs up / down", f"{s['thumbs_up']} / {s['thumbs_down']}")
        st.bar_chart(pd.Series(s["by_reason"]))
        st.write("Cost (USD, estimate):", s["cost_usd_total"])
    else:
        st.write(json.dumps(s))
