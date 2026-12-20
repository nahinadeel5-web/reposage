import streamlit as st

st.set_page_config(
    page_title="RepoSage API",
    page_icon="🔎",
    layout="centered",
)

st.title("RepoSage API")
st.success("The RepoSage API host is running.")

st.write(
    "This service provides the backend API for the RepoSage web application."
)

st.link_button("Open API documentation", "/api/docs")

st.caption("API health endpoint: /api/health")
