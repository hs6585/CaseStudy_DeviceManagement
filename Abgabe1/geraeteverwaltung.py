import streamlit as st


def run():
    st.write("Geräteverwaltung")

    current_device = st.selectbox(
        label="Gerät auswählen",
        options=["Gerät_A", "Gerät_B"],
    )

    with st.form("Device"):
        st.text_input("Gerätename", value=current_device)
        st.text_input("Geräte-Verantwortlicher", value="Max Mustermann")
        st.number_input("Wartungskosten in Euro", value=100.0)
        submitted = st.form_submit_button("Speichern")
        if submitted:
            st.write("Gerät gespeichert!")
