"""The MetricMind dashboard. Run: streamlit run frontend/app.py"""

import streamlit as st
from client import ApiError
from views import ask, evaluation, investigate, overview, quality

st.set_page_config(page_title="MetricMind AI", page_icon="📈", layout="wide")

page = st.navigation(
    [
        st.Page(overview.show, title="Overview", icon="📈", url_path="overview", default=True),
        st.Page(investigate.show, title="Investigate", icon="🔍", url_path="investigate"),
        st.Page(quality.show, title="Data quality", icon="🧪", url_path="quality"),
        st.Page(ask.show, title="Assistant", icon="💬", url_path="assistant"),
        st.Page(evaluation.show, title="Evaluation", icon="📏", url_path="evaluation"),
    ]
)

with st.sidebar:
    st.text_input(
        "Access key for AI features",
        type="password",
        key="access_key",
        help="The value of APP_ACCESS_KEY. It is kept only until you close this browser tab.",
    )
    st.caption("Portfolio project on public Olist data (2016 to 2018).")

try:
    page.run()
except ApiError as error:
    st.error(str(error))
