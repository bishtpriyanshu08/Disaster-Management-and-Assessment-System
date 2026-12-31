"""Capacity accounting and route sensitivity for an incident."""
import json
import streamlit as st
from modules.response.network import EXAMPLE,fetch,route,distance
from database.db_manager import get_connection,execute_query,get_disaster_event


def allocate(db,eid,item,team,change):
    if not item or not team or not isinstance(change,int) or change==0 or (team=="Store" and change<0):
        raise ValueError("Provide an item, destination and non-zero quantity.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        balances=dict(db.execute("SELECT team,sum(delta) FROM supplies WHERE event_id=? AND item=? GROUP BY team",(eid,item)))
        if team!="Store" and (balances.get("Store",0)<change or balances.get(team,0)+change<0):
            raise ValueError("Quantity exceeds stock or assigned balance.")
        db.execute("INSERT INTO supplies(event_id,item,team,delta) VALUES (?,?,?,?)",(eid,item,team,change))
        if team!="Store":
            db.execute("INSERT INTO supplies(event_id,item,team,delta) VALUES (?,?,?,?)",(eid,item,"Store",-change))


def inventory(eid):
    if not eid:
        st.info("Select an incident for supplies and team assignments.")
        return
    db=get_connection()
    st.caption("Select a team from Response Tasks. Receipts increase store stock. Issues and returns transfer stock.")
    teams=[r[0] for r in db.execute("SELECT DISTINCT owner FROM response_tasks WHERE event_id=? AND lower(owner)!='store'",(eid,))]
    item=st.selectbox("Supply",["Water (litres)","First aid kits","Blankets","Food packs","Rescue boats"])
    action=st.radio("Movement",["Receive","Issue","Return"],horizontal=True)
    if action!="Receive" and not teams:
        st.info("Assign a task to a team in Event Management first.")
    else:
        with st.form("movement_"+action,clear_on_submit=True):
            team=st.selectbox("Team",teams) if action!="Receive" else "Store"
            units=st.number_input("Units",1,1000000,1)
            if st.form_submit_button("Record movement"):
                try:
                    allocate(db,eid,item,team,-units if action=="Return" else units)
                    st.success("Movement recorded")
                except ValueError as exc:
                    st.warning(str(exc))
    rows=execute_query("SELECT item,team,sum(delta) AS units FROM supplies WHERE event_id=? GROUP BY item,team ORDER BY item,team",(eid,))
    if rows:
        st.dataframe(rows,hide_index=True,use_container_width=True)
        from dashboard.pages.reports_export import _dict_list_to_csv
        history=execute_query("SELECT * FROM supplies WHERE event_id=? ORDER BY id DESC",(eid,))
        st.download_button("Download movement ledger",_dict_list_to_csv(history),"movements.csv","text/csv")
        st.dataframe(history[:30],hide_index=True,use_container_width=True)


@st.cache_data(ttl=3600,max_entries=6)
def roads(point):
    return fetch(point)


def routes(eid):
    st.warning("Planning exercise only. Check road conditions and access locally. No turn restrictions, live closures or safety guarantee.")
    demo=st.radio("Network",["Rishikesh exercise","Incident facilities"],horizontal=True).startswith("Rishikesh")
    if demo:
        data=json.loads((EXAMPLE/"roads.json").read_text())
        a,b=(30.112,78.303),(30.128,78.322)
        st.caption("Two exercise points on a saved street network. Select a road below to model a closure.")
    else:
        event=get_disaster_event(eid) if eid else None
        if not event or None in (event["latitude"],event["longitude"]):
            st.info("Select a geolocated event first.")
            return
        a=event["latitude"],event["longitude"]
        facilities=execute_query("""SELECT hospital_name name,latitude,longitude,operational_status FROM hospitals WHERE event_id=?
            UNION ALL SELECT shelter_name,latitude,longitude,operational_status FROM shelters WHERE event_id=?""",(eid,eid))
        options=[dict(r,metres=round(distance(a,(r["latitude"],r["longitude"])))) for r in facilities
                 if None not in (r["latitude"],r["longitude"])]
        if not options:
            st.info("Add hospital or shelter coordinates under Infrastructure.")
            return
        options.sort(key=lambda r:r["metres"])
        st.caption("Straight-line distance from the incident point. Facility status needs confirmation.")
        st.dataframe(options,hide_index=True,use_container_width=True)
        option=st.selectbox("Destination",options,format_func=lambda r:r["name"])
        b=option["latitude"],option["longitude"]
        if not st.checkbox("Send area to OpenStreetMap Overpass for local streets"):
            return
        try:
            data=roads(a)
        except Exception:
            st.warning("Street data unavailable. No route calculated.")
            return
    ways=data["ways"]
    st.caption(f"© OpenStreetMap contributors · ODbL · {data['timestamp']} · Local extract only")
    original=route(ways,a,b)
    if not original or not original["ways"]:
        st.info("No distinct connected endpoints within the local extract. Check the point and facility.")
        return
    labels={r["id"]:f"{r['name']} · {r['id']}" for r in ways}
    closed=st.multiselect("Exclude complete road segments",original["ways"],format_func=labels.get)
    result=route(ways,a,b,closed)
    c,d=st.columns(2)
    c.metric("Base network distance",f"{original['metres']:,} m")
    d.metric("With exclusions",f"{result['metres']:,} m" if result else "Disconnected")
    st.caption(f"Endpoint gaps outside route · {original['gaps'][0]} m and {original['gaps'][1]} m. Blue is the baseline. Teal is the recalculated path.")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    fig,ax=plt.subplots(figsize=(9,4.5))
    ax.add_collection(LineCollection([[(lon,lat) for lat,lon in r["line"]] for r in ways],
                      colors=["#d14c33" if r["id"] in closed else "#cedae0" for r in ways],linewidths=1))
    for path,color in [(original,"#2453ae"),(result if closed else None,"#008271")]:
        if path:
            lat,lon=zip(*path['line'])
            ax.plot(lon,lat,color=color,lw=2.6)
    for name,point in zip(["A","B"],[a,b]):
        ax.text(point[1],point[0],name,weight="bold",fontsize=13)
    ax.set_aspect(1.15)
    ax.autoscale()
    ax.axis("off")
    st.pyplot(fig)
    plt.close(fig)
    if result:
        feature=dict(type="Feature",geometry=dict(type="LineString",coordinates=[[x,y] for y,x in result["line"]]),
            properties=dict(source="© OpenStreetMap contributors, ODbL",exercise=True,excluded=closed,
                            metres=result["metres"],endpoint_gaps=result["gaps"],snapshot=data["timestamp"]))
        st.download_button("Export route GeoJSON",json.dumps(feature),"route.geojson","application/geo+json")


def render():
    st.title("Response planner")
    eid=st.session_state.get("selected_event_id")
    first,second=st.tabs(["Road access","Team supplies"])
    with first:
        routes(eid)
    with second:
        inventory(eid)
