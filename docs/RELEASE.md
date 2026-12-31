# Local submission build

Use a private laptop with Python 3.11 (64 bit). Allow several GB for PyTorch and GIS packages. Run these commands from the folder containing app.py.

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python start.py
```

On Linux or macOS replace the activation line with `source .venv/bin/activate`. Installation needs internet. Startup runs on loopback. Set the first password in the terminal for **admin**. There is no factory password. Back up database/disaster.db with the server stopped. Do not distribute it. This branch introduces new tables without deleting old rows. Keep the launch directory and model files under trusted control. Do not load third-party pickle or PyTorch checkpoints from arbitrary uploads.

## Demo script

1. Sign in and run **Compare offline**. Enable the terrain option. Blue marks water on both dates. WorldCover is a historical map. Slope screening does not establish a landslide.
2. **Image Lab → Palu exercise** runs the footprint model and the crop classifier. Compare predicted roof shapes with annotations. The candidate count is a count of image regions. Under Model evaluation, vary the threshold and explain why recall falls.
3. **Response Planner → Road access** uses a packaged OpenStreetMap extract. Exclude segment 1278824668. The route grows from 2,864 to 4,602 metres. End gaps are excluded. This is a simulated closure with fixed endpoints.
4. Create the **Haldwani** training exercise in Event Management. Assign a task to Team A, open Team supplies, receive 12 kits, issue 7, try to issue another 6 and verify the rejection. Return 3. The store should have 8 and Team A should have 4. Download the ledger.
5. Use Reports & Export for the simulated incident. Keep it separate from real observations. The bilingual help panel supports topic matching and incident counts. It is not an emergency hotline or an open-ended language model.
6. For online analysis see EARTH_REVIEW.md. APIs can fail. Offline exercises need no map tiles. Never rely on a weather estimate or unconfirmed facility status for real dispatch.

## Reproducibility

Run `python -m unittest discover -s tests -v`. See tests/test_release.py for the route, terrain, accounts and stock cases. Run tests on a disposable local checkout because existing demo modules may create local files. For the roof model download the first train and test Parquet shards listed in EARTH_REVIEW.md. Install pyarrow. Run the following from a research copy. This overwrites the bundled weights.

```
python modules/change_detection/roofs.py train-00000-of-00017.parquet test-00000-of-00006.parquet
```

The compact U-Net uses pre-event mask labels only. Its evaluation is at 256 × 256, whereas the damage classifier is evaluated on supplied, native-resolution bounding boxes. Never combine these two metrics into one accuracy. The bundled Palu scene belongs to the evaluation subset. It is a walkthrough, not independent external validation.

## Operations and privacy

Administrator manages accounts, Coordinator edits all shared incident records and Observer sees aggregate counts only. Login failures lock the account for one minute after five failures. Idle sessions expire after 30 minutes at the next interaction. SQLite and upload folders are local and unencrypted. OS permissions, retention controls, external identity management, independent verification and institutional permissions are required before a pilot. Do not use personal field records. User-supplied text and model files must come from trusted sources. No official alert is sent.

For external services the point or bounding box is shared with providers. References and terms are in data/examples/ATTRIBUTION.md. Full local workflows use English. Hindi help, task text and PDF support are included.
