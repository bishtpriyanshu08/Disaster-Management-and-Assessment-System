"""Location-based review of dated observations and individual buildings."""
import io
import json
import zipfile
from datetime import date, timedelta

import folium
import numpy as np
from PIL import Image, ImageOps
import streamlit as st
from streamlit_folium import st_folium

from modules.change_detection import scenes
from dashboard.theme import page_header

catalog = st.cache_data(ttl=3600, max_entries=20)(scenes.windows)
read = st.cache_data(ttl=7200, max_entries=10)(scenes.read_scene)


def png(arr):
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def export(images, info, mask=None, grid=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, image in images.items():
            z.writestr(name + ".png", png(image))
        if mask is not None:
            from rasterio.io import MemoryFile
            with MemoryFile() as mem:
                with mem.open(driver="GTiff", width=mask.shape[1], height=mask.shape[0],
                              count=1, dtype="uint8", crs=grid[0], transform=grid[1],
                              nodata=255) as ds:
                    ds.write(mask, 1)
                z.writestr("water.tif", mem.read())
        z.writestr("review.json", json.dumps(info, indent=2))
    return buffer.getvalue()


def locate():
    from database.db_manager import get_disaster_event
    state = st.session_state
    eid = state.get("selected_event_id")
    event = get_disaster_event(eid) if eid else {}
    event = event or {}
    options = {"Rishikesh": (30.125, 78.315), "Joshimath": (30.55, 79.56),
               "Haridwar": (29.945, 78.164), "Kedarnath": (30.735, 79.067)}
    if event.get("latitude") is not None and event.get("longitude") is not None:
        options = {"Selected event": (event["latitude"], event["longitude"]), **options}
    c, d = st.columns(2)
    choice = c.selectbox("Start from", list(options))
    photo = d.file_uploader("Locate from GPS photo or GeoTIFF", type=["jpg", "jpeg", "png", "tif", "tiff"])
    center = options[choice]
    if photo:
        try:
            gps = scenes.photo_location(io.BytesIO(photo.getvalue()))
            if gps:
                center = gps
                st.caption("Image centre or EXIF camera position. Check that the subject is at this point.")
            else:
                st.info("No GPS tag. Click the map to locate the subject.")
        except Exception:
            st.warning("Unreadable GPS metadata. Choose a point on the map.")
    if state.get("gis_pick"):
        state.review_point = state.pop("gis_pick")
        state.origin = (eid, choice, center)
    if state.get("origin") != (eid, choice, center):
        state.origin = (eid, choice, center)
        state.review_point = center
    point = state.review_point
    m = folium.Map(location=point, zoom_start=12)
    folium.Marker(point, tooltip="Review centre").add_to(m)
    folium.Rectangle([[point[0]-.018, point[1]-.018/max(.1,np.cos(np.radians(point[0])))],
                      [point[0]+.018, point[1]+.018/max(.1,np.cos(np.radians(point[0])))]],
                     color="#008578", fill=True, tooltip="Approximate 4 km window").add_to(m)
    click = st_folium(m, height=325, width=1150, key=f"review-{center}",
                      returned_objects=["last_clicked"]).get("last_clicked")
    if click:
        picked = (round(click["lat"], 6), round((click["lng"]+180)%360-180, 6))
        if picked != point:
            state.review_point = picked
            st.rerun()
    st.caption(f"Click to move · {point[0]:.5f}, {point[1]:.5f} · 4 × 4 km · Map tiles and archive queries disclose the area to external providers.")
    return point


def water_map(mask, grid, point):
    from rasterio.transform import array_bounds
    from rasterio.warp import calculate_default_transform, reproject, transform_bounds

    crs, affine = grid
    bounds = array_bounds(*mask.shape, affine)
    target, width, height = calculate_default_transform(crs, "EPSG:3857", 400, 400, *bounds)
    pixels = np.zeros((height, width), dtype="uint8")
    reproject(mask, pixels, src_transform=affine, src_crs=crs,
              dst_transform=target, dst_crs="EPSG:3857", dst_nodata=255)
    west, south, east, north = transform_bounds(
        "EPSG:3857", "EPSG:4326", *array_bounds(height, width, target))
    layer = np.zeros((*pixels.shape, 4), dtype="uint8")
    layer[pixels == 1] = [17, 114, 213, 195]
    layer[pixels == 2] = [255, 92, 32, 225]
    layer[pixels == 255] = [40, 40, 40, 110]
    view = folium.Map(location=point, zoom_start=13)
    folium.raster_layers.ImageOverlay(layer, [[south, west], [north, east]],
                                     name="Water candidates").add_to(view)
    folium.LayerControl().add_to(view)
    st_folium(view, height=425, width=1100, returned_objects=[], key="water_review")


def show_pair(point, day, pair):
    pre, post = scenes.example() if day is None else [read(item, point) for item in pair]
    mask = scenes.water_change(pre, post)
    overlay = post[0].copy()
    overlay[mask == 1] = [17, 114, 213]
    overlay[mask == 2] = [255, 92, 32]
    overlay[mask == 255] //= 4
    images = {"before": pre[0], "after": post[0], "review": overlay}
    for name, scene in zip(("baseline_cover", "current_cover"), (pre, post)):
        cover = np.full_like(overlay, 48)
        for code, colour in [(4, [67,155,100]), (5, [217,166,96]), (6, [42,134,216])]:
            cover[(scene[2] == code) & scene[3]] = colour
        images[name] = cover
    a, b, c = st.columns(3)
    a.metric("Usable overlap", f"{100*np.mean(mask!=255):.1f}%")
    b.metric("Water on both dates", f"{np.sum(mask==1)/100:.2f} ha")
    c.metric("Possible new water", f"{np.sum(mask==2)/100:.2f} ha")
    for col, scene, label in zip(st.columns(2), pair, images):
        col.image(images[label], caption=label.title()+" · "+scene["properties"]["datetime"][:10], use_container_width=True)
    split = st.slider("Swipe between dates · before on the left", 0, 100, 50)
    swipe = post[0].copy()
    swipe[:, :split*4] = pre[0][:, :split*4]
    left, right = st.columns(2)
    left.image(swipe, caption="Before / after", use_container_width=True)
    right.image(overlay, caption="Blue · both dates   Orange · potential expansion   Darkened · excluded", use_container_width=True)
    with st.expander("Land cover · Sentinel scene classification"):
        st.caption("Green · vegetation   Sand · non-vegetated land   Blue · water   Grey · excluded")
        left, right = st.columns(2)
        left.image(images["baseline_cover"], caption="Before", use_container_width=True)
        right.image(images["current_cover"], caption="After", use_container_width=True)
    st.info("Surface water screening only. Seasonal river changes, terrain shadows and mixed pixels need review. Bare ground includes soil, rock and roofs. No building verdict at 10–20 m resolution.")
    if st.checkbox("Review land cover and potential landslide scars"):
        try:
            terrain_review(point,day,pre,post)
        except (OSError, ValueError, RuntimeError):
            st.warning("Terrain layers unavailable for this point. Satellite comparison remains available.")
    info = dict(center_lat_lon=point, event_date=str(day) if day else None, scenes=[f["id"] for f in pair],
                source="Contains modified Copernicus Sentinel data via Element 84 Earth Search",
                codes={0:"other or uncertain", 1:"water on both dates", 2:"possible new water", 255:"excluded"})
    st.caption(info["source"])
    if day and st.checkbox("Overlay water candidates on the street map"):
        water_map(mask, pre[4:], point)
    for col, (name, arr) in zip(st.columns(3), images.items()):
        col.download_button("Download "+name, png(arr), name+".png", "image/png")
    info.update(clear_pct=round(float(100*np.mean(mask!=255)),2),
                persistent_ha=float(np.sum(mask==1)/100), possible_ha=float(np.sum(mask==2)/100),
                acquired_utc=[f["properties"]["datetime"] for f in pair])
    bundle = export(images, info, mask, pre[4:])
    st.download_button("Download evidence ZIP · PNGs, GeoTIFF and metadata",
                       bundle, "review.zip", "application/zip")
    eid = st.session_state.get("selected_event_id")
    if eid and day:
        from database.db_manager import get_connection, get_disaster_event
        event = get_disaster_event(eid)
        st.subheader(f"Attach observations to {eid}")
        st.caption(f"{event['district']} · {event['state']} · {event['disaster_start_date']} · Selected point {point}")
        if str(day) != event["disaster_start_date"]:
            st.warning("The selected review date differs from the incident start date.")
        with st.form("archive_review"):
            note = st.text_input("Review note", max_chars=350)
            checked = st.checkbox("I checked the location and acquisition times for this incident")
            if st.form_submit_button("Save to incident"):
                if not checked or not note.strip():
                    st.warning("Confirm the scene pair and add a review note.")
                else:
                    db = get_connection()
                    with db:
                        cursor = db.execute("""INSERT INTO field_reviews
                            (event_id,scene_a,scene_b,latitude,longitude,clear_pct,persistent_ha,possible_ha,note,bundle)
                            VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
                            (eid, *info["scenes"], *point, info["clear_pct"], info["persistent_ha"],
                             info["possible_ha"], note.strip(), bundle))
                    if cursor.rowcount:
                        st.success("Saved. The comparison is available under Reports & Export.")
                    else:
                        st.info("This incident already includes the same point and scene pair.")


def satellite():
    point = locate()
    a, b = st.columns(2)
    today = date.today()
    initial = today-timedelta(days=14)
    eid = st.session_state.get("selected_event_id")
    if eid:
        from database.db_manager import get_disaster_event
        start = get_disaster_event(eid).get("disaster_start_date")
        if start:
            initial = min(date.fromisoformat(start[:10]), today)
    day = a.date_input("First possible impact date", initial, max_value=today, key=f"review_day_{eid}")
    span = b.selectbox("Days on each side", [14, 30, 60])
    key = point, day, span
    if st.button("Find Sentinel-2 scenes", type="primary"):
        st.session_state.search_key = key
        st.session_state.pop("pair_key", None)
    if st.session_state.get("search_key") != key:
        return
    groups = catalog(*key, today)
    if not all(groups):
        st.warning("No matching pair. Try a wider date window or an earlier date.")
        return
    pair = []
    for col, label, group in zip(st.columns(2), ("Before", "On or after"), groups):
        items = {f["id"]: f for f in group}
        def describe(i, items=items):
            p = items[i]["properties"]
            return f"{p['datetime'][:10]} · {p['eo:cloud_cover']:.1f}% tile cloud · {i}"
        pair.append(items[col.selectbox(label, list(items), format_func=describe)])
    selection = key, tuple(f["id"] for f in pair)
    if st.button("Compare selected scenes"):
        st.session_state.pair_key = selection
    if st.session_state.get("pair_key") == selection:
        show_pair(point, day, pair)


def building():
    from modules.change_detection.buildings import score
    st.warning("Experimental xBD classifier · Use one tightly cropped building in two aligned overhead photos. No street photos, maps or Sentinel tiles. The score is not a probability of collapse.")
    photos = []
    for col, label in zip(st.columns(2), ["Before building", "After building"]):
        file = col.file_uploader(label, type=["jpg","jpeg","png"])
        if file:
            with Image.open(file) as im:
                if max(im.size)>4096:
                    st.error("Crop to a single building before upload.")
                    return
                arr = np.array(ImageOps.exif_transpose(im).convert("RGB"))
            col.image(arr, use_container_width=True)
            photos.append(arr)
    if len(photos) != 2:
        return
    a, b = photos
    if a.shape != b.shape:
        st.warning("Align both images to exactly the same grid before review.")
        return
    h, w = a.shape[:2]
    if max(h, w) > 180 or st.checkbox("Crop the same roof from both images"):
        x1, x2 = st.slider("Horizontal bounds in pixels", 0, w, (0, min(w, 90)))
        y1, y2 = st.slider("Vertical bounds in pixels", 0, h, (0, min(h, 90)))
        if x2 <= x1 or y2 <= y1:
            return
        a, b = a[y1:y2, x1:x2], b[y1:y2, x1:x2]
        left, right = st.columns(2)
        left.image(a, caption="Reference crop", width=220)
        right.image(b, caption="Target crop", width=220)
    if min(a.shape[:2]) < 16 or max(a.shape[:2]) > 180 or min(z.mean(2).std() for z in (a,b)) < 4:
        st.warning("Use matching, clear 16–180 pixel crops at native resolution.")
        return
    if not st.checkbox("I checked the same roof, scale, orientation and alignment on both dates"):
        return
    if np.array_equal(a, b):
        st.warning("Identical images. Select two independent acquisitions.")
        return
    s = score(a, b)
    result = "Major damage candidate" if s >= .75 else "Uncertain" if s >= .25 else "Weak evidence for major damage"
    st.metric(result, f"{s:.2f}")
    st.caption("xBD test subset · 248 correct alerts out of 348 at 0.75. Missed 605 of 853 major or destroyed examples. Not validated for Uttarakhand.")
    st.caption("Class 1 groups major damage and destruction. Confirm with field evidence. A low score cannot establish safety.")
    st.download_button("Download building review", export({"before":a,"after":b},
                       dict(model="xBD logistic v1", score=s, review=result, limitation="Experimental, field check required", attribution="Gupta et al. 2019 xBD, Maxar Open Data, CC BY-NC-SA 4.0")), "building.zip")


def render():
    page_header("Earth Review", "Compare dated imagery and inspect possible damage", "🌏")
    mode = st.radio("Evidence type", ["Satellite history", "Rishikesh offline", "Building pair"], horizontal=True, key="review_mode")
    try:
        if mode == "Satellite history":
            satellite()
        elif mode == "Rishikesh offline":
            st.info("River baseline · Real March 2024 imagery, no disaster assumed. Try the swipe and download the comparison.")
            pair = [
                dict(id="S2B_44RKU_20240309_0_L2A", properties=dict(datetime="2024-03-09T05:40:26Z")),
                dict(id="S2A_44RKU_20240314_0_L2A", properties=dict(datetime="2024-03-14T05:40:31Z")),
            ]
            show_pair((30.125, 78.315), None, pair)
        else:
            building()
    except Exception as exc:
        st.error(f"Review unavailable ({type(exc).__name__}). Check the input, network and scene coverage. No substitute data used.")
        if isinstance(exc, ValueError):
            st.text(str(exc))


@st.cache_data(ttl=86400,max_entries=6)
def terrain_tiles(point,crs,grid):
    from modules.change_detection.terrain import context
    return context(point,crs,grid)


def terrain_review(point,day,pre,post):
    from modules.change_detection.terrain import analyse
    from modules.response.network import EXAMPLE
    st.subheader("Terrain and land cover")
    if day:
        dem,cover=terrain_tiles(point,*pre[4:])
    else:
        with np.load(EXAMPLE/"terrain.npz") as example:
            dem,cover=example["dem"],example["cover"]
    slope,valid,scar=analyse(pre,post,dem,cover)
    colors={10:(29,110,68),20:(147,170,84),30:(191,212,108),40:(255,203,94),
            50:(206,93,78),60:(188,158,120),70:(245,245,245),80:(39,118,202),
            90:(82,189,193),95:(39,145,120),100:(184,148,160)}
    names=["Tree cover","Shrubs","Grassland","Crops","Built-up","Bare or sparse","Snow","Water","Wetlands","Mangroves","Moss"]
    paint=np.zeros_like(post[0])
    classes=[]
    for name,(code,color) in zip(names,colors.items()):
        selected=cover==code
        paint[selected]=color
        if selected.any():
            classes.append(dict(cover=name,hectares=float(selected.sum()/100)))
    changes=post[0].copy()
    changes[~valid]//=4
    changes[scar]=[255,60,25]
    a,b=st.columns(2)
    a.image(paint,caption="ESA WorldCover 2021 · historical reference",use_container_width=True)
    b.image(changes,caption="Red · steep vegetation loss to exposed ground",use_container_width=True)
    a.dataframe(classes,hide_index=True,use_container_width=True)
    b.metric("Review for slope failure",f"{scar.sum()/100:.2f} ha")
    b.caption(f"{valid.mean():.1%} joint coverage. Construction, harvesting and fire can give similar signals. Bare ground may include soil or rock.")
    st.caption("Screening rule · slope ≥20°, initial NDVI >0.45, loss >0.30, vegetation to bare class, ≥12 connected pixels. No geotechnical validation.")
    st.caption("Modified Copernicus DEM GLO-30, DLR / Airbus / EU / ESA. ESA WorldCover 2021, CC BY 4.0. The 30 m surface model is resampled to 10 m.")
    st.download_button("Download slope review",png(changes),"slope-review.png")
