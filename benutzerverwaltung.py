import streamlit as st

def update_name_tab_benutzer():
    st.session_state.name = st.session_state.ti_tab_benutzer_name
    #st.session_state.ti_tab2_name = st.session_state.ti_tab1_name

def run():
    st.title("Benutzerverwaltung")

    st.text_input("Geben sie ein Benutzername ein", key="ti_tab_benutzer_name", on_change=update_name_tab_benutzer)
