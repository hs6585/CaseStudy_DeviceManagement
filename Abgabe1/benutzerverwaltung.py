import streamlit as st


def run():
    st.write("Benutzerverwaltung")

    with st.form("User"):
        st.text_input("Benutzername")
        st.text_input("E-Mail-Adresse")
        submitted = st.form_submit_button("Nutzer anlegen")
        if submitted:
            st.write("Nutzer angelegt!")
