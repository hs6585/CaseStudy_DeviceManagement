import streamlit as st
import geraeteverwaltung as tab_geraete
import benutzerverwaltung as tab_benutzer

if "name" not in st.session_state:
    st.session_state.name = ""
if "ti_tab_geraete_name" not in st.session_state:
    st.session_state.ti_tab_geraete_name = ""
if "ti_tab_benutzer_name" not in st.session_state:
    st.session_state.ti_tab_benutzer_name = ""

def reset():
   st.session_state.name = ""
   st.session_state.ti_tab_geraete_name = ""
   st.session_state.ti_tab_benutzer_name = ""
   # make the text_input widgets reset
   tab_geraete.update_name_tab_geraete()
   tab_benutzer.update_name_tab_benutzer()


st.write("Current Session State:")
st.session_state

tabGeraete, tabBenutzer = st.tabs(["Tab Geräte", "Tab Benutzer"])

with tabGeraete:
   tab_geraete.run()
with tabBenutzer:
   tab_benutzer.run()

st.button("Reset Session State", on_click=reset)

