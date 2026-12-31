import sqlite3
import json
import unittest
from unittest.mock import patch
import numpy as np
from database import db_manager
from dashboard import access
from dashboard.pages.planner import allocate
from modules.response.network import route,EXAMPLE
from modules.change_detection import terrain,scenes


class Release(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        self.db.executescript(db_manager.SCHEMA_SQL)
        self.addCleanup(self.db.close)

    def test_password_and_disable(self):
        with patch.object(access,"get_connection",return_value=self.db):
            access.create("student","example-only-pass","Observer")
            self.assertFalse(access.authenticate("student","wrong"))
            self.assertEqual(access.authenticate("student","example-only-pass"),("student",0))
            self.db.execute("UPDATE accounts SET enabled=0")
            self.assertFalse(access.authenticate("student","example-only-pass"))

    def test_stock_conservation(self):
        allocate(self.db,"A","kits","Store",12)
        allocate(self.db,"A","kits","Alpha",7)
        with self.assertRaises(ValueError):
            allocate(self.db,"A","kits","Beta",6)
        with self.assertRaises(ValueError):
            allocate(self.db,"A","kits","Alpha",-8)
        allocate(self.db,"A","kits","Alpha",-3)
        self.assertEqual(dict(self.db.execute("SELECT team,sum(delta) FROM supplies GROUP BY team")),{"Store":8,"Alpha":4})

    def test_real_street_detour(self):
        ways=json.loads((EXAMPLE/"roads.json").read_text())["ways"]
        a,b=(30.112,78.303),(30.128,78.322)
        self.assertEqual(route(ways,a,b)["metres"],2864)
        self.assertEqual(route(ways,a,b,[1278824668])["metres"],4602)

    def test_disconnected(self):
        w=[dict(id=1,one=True,line=[[30.,78.],[30.01,78.]])]
        self.assertIsNone(route(w,(30.01,78.),(30.,78.)))
        self.assertIsNone(route(w,(30.,78.),(30.01,78.),[1]))

    def test_stable_river(self):
        with np.load(EXAMPLE/"terrain.npz") as t:
            _,v,c=terrain.analyse(*scenes.example(),t["dem"],t["cover"])
        self.assertGreater(v.mean(),.8)
        self.assertFalse(c.any())

    def test_slope_exclusions(self):
        a,b=scenes.example()
        a[1][:,:,0],a[1][:,:,3]=.04,.45
        b[1][:,:,0],b[1][:,:,3]=.20,.21
        a[2][:],b[2][:]=4,5
        h=np.indices((400,400))[0]*7.
        ref=np.full((400,400),10)
        self.assertTrue(terrain.analyse(a,b,h,ref)[2].any())
        self.assertFalse(terrain.analyse(a,b,h*0,ref)[2].any())
        self.assertFalse(terrain.analyse(a,b,h,ref*5)[2].any())

    def test_footprint_survey(self):
        from modules.change_detection.roofs import load_model,batch_review
        with np.load(EXAMPLE/"palu.npz") as d:
            a,b=d["t1_image"],d["t2_image"]
            model=load_model()
            overlay,mask,rows=batch_review(a,b,model)
            self.assertEqual(overlay.shape,a.shape)
            self.assertEqual(mask.shape,a.shape[:2])
            self.assertTrue(rows)
            self.assertTrue(all(0<=r["score"]<=1 for r in rows))
            with self.assertRaises(ValueError):
                batch_review(a,a,model)
