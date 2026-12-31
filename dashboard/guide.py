"""Bilingual navigation and grounded incident lookups. No external LLM."""
import streamlit as st
from database.db_manager import execute_query


def show():
    hindi = st.sidebar.toggle("हिंदी सहायता", key="hindi")
    with st.sidebar.expander("सहायता और घटना के आँकड़े" if hindi else "Incident assistant",expanded=hindi):
        eid=st.session_state.get("selected_event_id")
        question=st.text_input("काम, नक्शा, रिपोर्ट, इमारत या मौसम पूछें" if hindi else "Ask about tasks, maps, reports, buildings or weather")
        text=question.strip().lower()
        choices=[
            (("task","काम","कार्य"),"📋 Event Management","Open tasks","बाकी काम","SELECT count(*) n FROM response_tasks WHERE event_id=? AND status!='Done'"),
            (("building","इमारत","भवन"),"🔬 Image Lab","Inspect aligned roof pairs","इमारतों की तस्वीरें जाँचें",None),
            (("report","रिपोर्ट"),"📄 Reports & Export","Download incident evidence","घटना की रिपोर्ट डाउनलोड करें",None),
            (("weather","मौसम"),"🌦️ Weather & Alerts","Weather records","मौसम रिकॉर्ड","SELECT count(*) n FROM weather_observations WHERE event_id=?"),
            (("route","road","रास्त","सड़क"),"🚑 Response Planner","Compare road closures","बंद रास्तों की तुलना करें",None),
            (("map","water","बाढ़","नक्श","पानी"),"🌏 Earth Review","Saved comparisons","सहेजी गई तुलना","SELECT count(*) n FROM field_reviews WHERE event_id=?")]
        for words,target,en,hi,query in choices:
            if text and not any(word in text for word in words):
                continue
            label=hi if hindi else en
            if query and eid:
                label+=f" · {execute_query(query,(eid,))[0]['n']}"
            if st.button(label,key="guide_"+target):
                st.session_state.destination=target
                st.rerun()
            if text:
                return
        if text:
            st.caption("विषय नहीं मिला। खाली छोड़कर विकल्प देखें।" if hindi else "Clear the question to see supported topics.")
