# Earth Review

Use Python 3.11 in a fresh virtual environment. Install the root requirements and run `python -m streamlit run app.py`. Open **Earth Review**. No Sentinel API key is required. Keep the Streamlit server private. Uploads may contain sensitive GPS information. Online tiles and searches disclose the approximate area to map and catalog providers.

## Three-minute demonstration

1. Start with **Rishikesh offline**. The two stored scenes are a control example with an existing river. Drag the divider to inspect the same ground. Check the usable overlap before interpreting the colours.
2. For a new case choose **Satellite history**. Pick a map point, choose a preset or upload a GPS-tagged photo or GeoTIFF. The camera position can differ from the subject. Untagged images need a click. The last India map point also fills the Event Management form. The GIS map hands its clicked point to Earth Review.
3. Set the first possible impact date. The left search ends the previous day. The right search includes the chosen day. Dates use UTC. Verify the time if an acquisition on that day might precede the event. Pick the clearest local coverage. Scenes are ranked by cloud percentage over the entire tile. Archives can lag and the latest scene may be cloudy.
4. Compare, inspect the street overlay, then download the PNGs or ZIP. Open water.tif in QGIS. Use the JSON scene IDs to reproduce your selection. Buildings require separate high-resolution overhead photographs.
5. Open **Building pair**, upload two aligned views, crop the same single roof, then review the score. Use **Event Management → Response Tasks** to assign a field check manually.

## Surface-water method

[Earth Search](https://earth-search.aws.element84.com/v1) supplies Sentinel-2 L2A COG assets. Contains modified Copernicus Sentinel data (2024 for the stored example). Each scene is resampled to a common 400 × 400 UTM grid with 10 m spacing. SWIR and scene classification originate at 20 m. Resampling does not create new detail. Only vegetation, non-vegetated land and water are counted as usable. At least 60% joint coverage is required. Shadows, clouds and snow can still be misclassified.

Water requires scene class 6, green above NIR, SWIR below 0.12 and MNDWI above 0.15. Code 1 denotes water on both dates. Code 2 denotes candidate expansion outside a two-pixel buffer around earlier class-6 water, in connected groups of at least nine pixels. Code 255 marks excluded pixels. Zero includes other or ambiguous surfaces. This conservative rule may miss narrow channels and muddy water. Changes in reservoirs, tides and season can also trigger it. Bare soil, buildings and rock can share class 5. An empty mask cannot rule out a disaster.

## Building model and validation

[Gupta et al. 2019, xBD / xView2](https://xview2.org/), Maxar Open Data imagery, [Parquet mirror](https://huggingface.co/datasets/kshitijrajsharma/xview2-xbd/tree/main/data). Observe [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) for the xBD-derived model. Check upstream rights before redistribution or institutional reuse. No raw xBD imagery is bundled.

To reproduce the subset experiment install pyarrow and run

```bash
python modules/change_detection/buildings.py train-00000-of-00017.parquet test-00000-of-00006.parquet
```

This replaces xbd.json. Re-evaluate after any retraining. Each sample is a single-class connected component from the annotated post-event building mask, at least 300 pixels, bounded by 16–180 pixels per side. The same rectangle is taken from both dates. This assumes the building location is already known. Manual crops may perform worse. Features summarize RGB, brightness, edges, saturation range and differences. Class-balanced logistic regression uses the training split for scaling and fitting. Labels 1–2 represent no or minor damage and 3–4 major damage or destruction.

4,655 training crops and 3,029 test crops from separate first shards. Of 853 severe test examples, 523 were flagged at 0.50. Precision 51.3%, recall 61.3%, F1 55.9%. At the UI threshold 0.75 there were 248 true alerts, 100 false alerts and 605 missed severe examples. Lower scores are for review too. Neither threshold is calibrated for safety decisions. Validation uses supplied masks and does not establish geographic generalization to India.

Before field use obtain independently annotated local imagery with dates and permissions, hold out entire events and regions, assess precision and recall by disaster type, measure water-mask IoU against field references and require independent review. Never infer rescue priority, building safety or casualties from these screens alone.
