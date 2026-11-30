import streamlit as st

def update_name_tab_geraete():
    st.session_state.name = st.session_state.ti_tab_geraete_name
    #st.session_state.ti_tab2_name = st.session_state.ti_tab_geraete_name

def run():
    st.title("Geräteverwaltung")
    # key erstellt eine eindeutige ID für das Element gleichzeitig wird der Wert in der Session gespeichert
    # on_change wird ausgeführt, wenn sich der Wert ändert
    st.text_input("Geben Sie den Gerätenamen ein", key="ti_tab_geraete_name", on_change=update_name_tab_geraete)
    