import io
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from database import db_manager as db
from dashboard.pages.reports_export import _generate_pdf_report, _dict_list_to_csv
from modules.population_analysis.population_analyzer import PopulationAnalyzer


class IncidentWorkflow(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.addCleanup(self.conn.close)
        override = patch.object(db, "get_connection", return_value=self.conn)
        override.start()
        self.addCleanup(override.stop)
        self.conn.executescript(db.SCHEMA_SQL)
        self.conn.execute("""INSERT INTO disaster_events
          (event_id,disaster_type,state,district,city,reported_date)
          VALUES ('A','Flood','Uttarakhand','Dehradun','ऋषिकेश','2024-03-12')""")

    def test_pdf_can_be_downloaded(self):
        self.conn.execute("INSERT INTO response_tasks VALUES(1,'A','नदी की जाँच','Team A','Normal','2024-04-01','Pending')")
        pdf = _generate_pdf_report("A", db.get_disaster_event("A"), ["Event Details","Response Tasks"])
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_district_scope_and_area(self):
        analyzer = PopulationAnalyzer()
        with TemporaryDirectory() as folder:
            path = Path(folder)/"input.csv"
            path.write_text("state,district,year,population,area_sqkm\nUttarakhand,Dehradun,2011,20000,100\nUttarakhand,Other,2011,70000,100\n")
            analyzer.import_census_csv(path, "A")
        self.assertIn("error",analyzer.calculate_exposure("A"))
        self.assertIn("error",analyzer.calculate_exposure("A", 101))
        result = analyzer.calculate_exposure("A", 5)
        self.assertEqual(result["estimated_exposed_population"], 1000)
        self.assertEqual(analyzer.calculate_exposure("A")["estimated_exposed_population"], 1000)

    def test_repeat_outputs(self):
        data = dict(event_id="A", location_name="Rishikesh", recommendation_text="Review")
        for save in (db.insert_recommendation, db.insert_priority):
            self.assertEqual(save(data), save(data))

    def test_csv_cells(self):
        self.assertIn("'=1+1",_dict_list_to_csv([{"name":"=1+1"}]))
