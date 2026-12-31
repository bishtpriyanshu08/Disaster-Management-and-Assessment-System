# Final-year demonstration

## Five-minute walkthrough

**0–1 minute. Start with a control.** Open Earth Review → Rishikesh offline. Show the March 2024 river on both dates. Explain why a blue pixel alone cannot establish flooding. Swipe between the scenes. Report 89.45% usable overlap, 47.89 ha of water observed twice and zero candidate expansion under the selected rules. This does not establish that the entire district was safe.

**1–2 minutes. Show spatial evidence.** For an online repeat, select Rishikesh in Satellite history and set 12 March 2024. Choose 9 and 14 March. Open the street overlay. A GPS photo gives its camera location. A GeoTIFF supplies its centre. A plain image needs a map click. Check the dates and point before attaching a comparison to a matching incident. Download the GeoTIFF and inspect codes 1, 2 and 255 in QGIS. Do not attach the Rishikesh control to the Haldwani exercise.

**2–3 minutes. Demonstrate the separate training incident.** In Event Management, generate the Haldwani simulation. Explain which reports, road closures and alerts are synthetic. Open the incident map and toggle hospitals and shelters. From Overview choose Manage tasks. Assign a road inspection to Team A, set a deadline and change the status. Show updated counts in Overview.

**3–4 minutes. Explain the model.** Open AI Model Center. Describe the xBD training and test split. At 0.75 the building screen found 248 of 853 severe examples and raised 100 false alerts. An absence of alerts is insufficient to declare a structure safe. This is a supervised classifier on selected roof crops. The Sentinel screen uses spectral rules. The emergency priority score is rule based.

**4–5 minutes. Show accountability.** Export the task list, incident PDF and summary. Show an unfilled section when evidence is unavailable. For district exposure, import a CSV and supply the documented affected area. The estimate equals district population multiplied by affected area divided by district area. Explain why uneven settlement patterns can bias it.

## Prepare before the viva

- Install requirements in a fresh Python 3.11 environment and run `python -m streamlit run app.py`.
- Use `python -m unittest discover -s tests -v` for the regression suite. The SAR smoke test uses a small synthetic subset.
- Save a comparison ZIP in advance. Street maps, new satellite queries and current weather need connectivity. Do not present a current weather estimate as a historical observation.
- Use only approved images and anonymized reports. Keep this local demo private. Authentication, independent field validation and deployment hardening are outside this prototype.
