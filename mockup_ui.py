import streamlit as st
import geraeteverwaltung as tab_geraete
import benutzerverwaltung as tab_benutzer

st.write("Gerätemanagement")

tabGeraete, tabBenutzer = st.tabs(["Tab Geräte", "Tab Benutzer"])

with tabGeraete:
    tab_geraete.run()
with tabBenutzer:
    tab_benutzer.run()
