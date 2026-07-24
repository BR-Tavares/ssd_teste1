import unittest
from backend.climate_service import fetch_climate_and_compute_gdd
from backend.state_graph import node_mantenance_and_cost, node_decision_engine

class TestSSDLangGraph(unittest.TestCase):

    def test_climate_service(self):
        for city in ["Pirassununga, SP", "Uberaba - MG", "Ribeirão Preto"]:
            res = fetch_climate_and_compute_gdd(city)
            self.assertIn("municipality", res)
            self.assertIn("accumulated_gdd", res)
            self.assertIn("avg_temperature", res)
            self.assertIn("avg_soil_moisture", res)
            self.assertGreaterEqual(res["pasture_yield_kg_ha"], 1200.0)
            self.assertLessEqual(res["pasture_yield_kg_ha"], 5500.0)
            self.assertIsNotNone(res["latitude"])
            self.assertIsNotNone(res["longitude"])


    def test_mantenance_and_cost_node(self):
        state = {
            "area_ha": 50.0,
            "num_animals_ua": 85.0,
            "municipality": "Pirassununga, SP",
            "cost_gmd": 0.30,
            "pasture_yield_kg_ha": 3000.0,
            "active_nodes": []
        }
        
        out = node_mantenance_and_cost(state)
        self.assertEqual(out["stocking_rate_ua_ha"], 1.70)
        self.assertIn("maintenance_dmi_kg_ha_day", out)
        self.assertIn("cost_dmi_kg_ha_day", out)
        self.assertIn(out["gmd_status_color"], ["green", "yellow", "red"])
        self.assertIn("arrobas_balance_month", out)

    def test_decision_engine_overstocking(self):
        state = {
            "area_ha": 50.0,
            "num_animals_ua": 100.0,
            "municipality": "Pirassununga, SP",
            "cost_gmd": 0.30,
            "ecc_score": 2.5,
            "fecal_score": 2.0,
            "stocking_rate_ua_ha": 2.0,
            "carrying_capacity_ua_ha": 1.2,
            "active_nodes": []
        }
        
        out = node_decision_engine(state)
        self.assertEqual(out["decision_action"], "REDUZIR_LOTACAO")
        self.assertEqual(out["trend_arrow"], "DOWN_RED")
        self.assertGreater(out["recommended_reduction_ua"], 0.0)

    def test_decision_engine_balanced(self):
        state = {
            "area_ha": 50.0,
            "num_animals_ua": 50.0,
            "municipality": "Pirassununga, SP",
            "cost_gmd": 0.30,
            "ecc_score": 3.5,
            "fecal_score": 3.0,
            "stocking_rate_ua_ha": 1.0,
            "carrying_capacity_ua_ha": 1.5,
            "active_nodes": []
        }
        
        out = node_decision_engine(state)
        self.assertEqual(out["decision_action"], "MANTER_LOTACAO")
        self.assertEqual(out["trend_arrow"], "RIGHT_GREEN")
        self.assertEqual(out["recommended_reduction_ua"], 0.0)

if __name__ == "__main__":
    unittest.main()
