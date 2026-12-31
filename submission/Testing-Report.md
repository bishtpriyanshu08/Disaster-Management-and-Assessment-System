# Disaster Assessment System | Verification record

Run on Linux with Python 3.12 in the development environment. Run the regression suite from the repository root with `python -m unittest discover -s tests`. The recorded run passed 76 tests in 32 seconds.

| Exercise | Observed result |
| --- | --- |
| Streamlit AppTest with temporary SQLite database | Administrator sign-in and page navigation succeeded |
| Offline terrain and routing | Rishikesh example loaded. The example road closure increased route distance from 2,864 m to 4,602 m |
| Paired imagery | Palu example returned eight proposed crops, three flagged for review |
| Evaluation screen | Displayed separate footprint and damage metrics |
| Dependency resolution | Python 3.11 dependency resolution succeeded |

## Interpretation

The footprint model had 28.9% pixel precision and 81.9% recall. The paired damage classifier had 71.3% precision and 29.1% recall on annotated examples. These measure different tasks. Neither result measures end-to-end accuracy in Uttarakhand. Review proposed regions and inspect unflagged areas manually.

## Presentation machine checks

On the target laptop, launch the app, sign in, run the bundled samples, export a report and reopen it. Verify browser map clicks and live image availability with the venue network. Windows installation, external data availability and field accuracy remain unverified.
