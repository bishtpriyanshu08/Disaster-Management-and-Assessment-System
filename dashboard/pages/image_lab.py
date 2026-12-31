"""Traceable screening with fixed evaluation thresholds."""
import io
import json
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image
from modules.change_detection import roofs
from modules.response.network import EXAMPLE
from dashboard.pages.earth_review import png


@st.cache_resource
def model():
    return roofs.load_model()


def metrics(counts):
    tn,fp,fn,tp=counts
    a,b,c=st.columns(3)
    a.metric("Precision",f"{tp/max(tp+fp,1):.1%}")
    b.metric("Recall",f"{tp/max(tp+fn,1):.1%}")
    c.metric("F1",f"{2*tp/max(2*tp+fp+fn,1):.1%}")
    st.table(pd.DataFrame([[tn,fp],[fn,tp]],index=["Actual negative","Actual positive"],
                          columns=["Predicted negative","Predicted positive"]))


def evaluation():
    report=json.loads((roofs.HERE/"footprints.json").read_text())
    st.subheader("Building footprint segmentation")
    st.caption(f"Compact U-Net · {report['train']} training tiles · {report['test']} test tiles · pixel threshold 0.65")
    metrics(report["counts"])
    st.line_chart(pd.DataFrame({"Training loss":report["loss"]},index=range(1,len(report["loss"])+1)),height=190)
    st.subheader("Major damage or destruction")
    cut=st.select_slider("Score threshold",options=[.25,.50,.75,.90,.95],value=.75)
    alerts,tp={.25:(1957,788),.50:(1019,523),.75:(348,248),.90:(125,111),.95:(66,63)}[cut]
    metrics([2176-alerts+tp,alerts-tp,853-tp,tp])
    st.caption("3,029 annotated test crops. These scores assume known building locations. Automatic candidates introduce additional errors.")
    st.write(f"At this threshold {853-tp} severe cases were missed and {alerts-tp} alerts were false. Changing this chart does not change the deployed threshold.")


def candidates():
    source=st.radio("Image source",["Palu exercise","Aligned aerial images"],horizontal=True)
    if source=="Palu exercise":
        with np.load(EXAMPLE/"palu.npz",allow_pickle=False) as data:
            a,b=data["t1_image"],data["t2_image"]
            truth=data["t1_mask"]
        st.caption("xBD · Palu tsunami, tile 143 · Gupta et al. (2019) / Maxar Open Data · CC BY-NC-SA 4.0")
    else:
        cols=st.columns(2)
        files=[col.file_uploader(name,type=["jpg","jpeg","png"]) for col,name in zip(cols,["Before","After"])]
        if not all(files) or not st.checkbox("Same place, pixel grid and orientation. Both are high-resolution overhead views."):
            return
        def read(f):
            with Image.open(io.BytesIO(f.getvalue())) as im:
                if max(im.size)>2048:
                    raise ValueError("Crop a region of up to 2048 pixels per side.")
                return np.asarray(im.convert("RGB"))
        a,b=map(read,files)
    left,right=st.columns(2)
    left.image(a,caption="Before",use_container_width=True)
    right.image(b,caption="After",use_container_width=True)
    overlay,mask,rows=roofs.batch_review(a,b,model())
    st.image(overlay,caption="Red · check for major damage    Yellow · uncertain    Teal · weak signal",use_container_width=True)
    st.write(f"{len(rows)} candidate regions passed crop checks. Nearby roofs can merge. A missing detection does not indicate safety.")
    if source=="Palu exercise":
        with st.expander("Compare predicted footprints with human annotations"):
            x,y=st.columns(2)
            x.image(mask*255,caption="Predicted",use_container_width=True)
            y.image((truth>0).astype('uint8')*255,caption="Annotated",use_container_width=True)
    if rows:
        st.dataframe(rows,use_container_width=True,hide_index=True)
        r=st.selectbox("Inspect candidate",rows,format_func=lambda r:f"Region {r['id']} · {r['review']}")
        x,y,w,h=[r[key] for key in ("x","y","width","height")]
        for col,im,label in zip(st.columns(2),(a,b),("Before","After")):
            col.image(im[y:y+h,x:x+w],caption=label,width=195)
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("review.png",png(overlay))
        z.writestr("footprints.png",png(mask*255))
        z.writestr("regions.csv",pd.DataFrame(rows).to_csv(index=False))
        z.writestr("source.txt",source+" · Unverified academic screen. Coordinates in pixels from top left. Model and exercise: xBD / Maxar Open Data, Gupta et al. 2019, CC BY-NC-SA 4.0")
    st.download_button("Download candidate review",out.getvalue(),"building-review.zip","application/zip")


def render():
    st.title("Image Lab")
    st.warning("Research prototype · Roof candidates need field checks. Use high-resolution imagery, never Sentinel tiles for individual buildings.")
    choice=st.radio("Analysis",["Building survey","Model evaluation"],horizontal=True)
    if choice=="Model evaluation":
        evaluation()
    else:
        try:
            candidates()
        except (ValueError,OSError,Image.DecompressionBombError) as exc:
            st.warning(str(exc))
