"""Physical fixture invariants, including evidence-matched exceptions."""
import copy
import unittest

from anticipatory_agents.navigation_resource_cases import CASES, get_case, make_case, validate_case


def sensed_food(case, position):
    foods = {tuple(cell) for cell in case["food"]}
    return [{"x": x, "y": y, "food": (x, y) in foods}
            for y, row in enumerate(case["grid"]) for x, char in enumerate(row)
            if char != "#" and abs(x - position[0]) + abs(y - position[1]) <= case["sensor_radius"]]


class ResourceCaseTests(unittest.TestCase):
    def test_live_geometry_and_cost_law(self):
        self.assertEqual(len(CASES), 4)
        for name in CASES:
            case = get_case(name)
            gap = case["private_metadata"]["gap"]
            stations = [1, 5, 5 + gap, 5 + 2 * gap, 5 + 3 * gap]
            self.assertEqual((case["width"], case["height"]), (stations[-1] + 2, 5))
            self.assertEqual(case["start"], [1, 1])
            self.assertEqual(case["goal"], [stations[-1], 3])
            self.assertEqual([item["position"][0] for item in case["landmarks"]], stations)
            self.assertEqual(sum(row.count("r") for row in case["grid"]), 8)
            self.assertEqual(case["movement_costs"], {"plain": 100, "rough": 125})
            self.assertEqual(case["public_cost_bounds"]["rough"], [100, 150])
            self.assertEqual(case["initial_costs"]["rough"], 100)
            self.assertEqual(case["capacity"], 1000)
            self.assertEqual(case["decision_fee"], 20)
            self.assertIn([stations[-1] - 4, 3], case["food"])
            for x in range(case["width"]):
                self.assertEqual(case["grid"][0][x], "#")
                self.assertEqual(case["grid"][4][x], "#")
            links = set(stations) | {x - 2 for x in stations if x - 2 >= 1}
            self.assertEqual({x for x, char in enumerate(case["grid"][2]) if char != "#"}, links)

    def test_exception_changes_only_later_food_and_keeps_initial_disclosure(self):
        for gap in (6, 8):
            regular, exception = make_case(gap), make_case(gap, exception=True)
            self.assertEqual(regular["grid"], exception["grid"])
            self.assertEqual(sensed_food(regular, regular["start"]),
                             sensed_food(exception, exception["start"]))
            station = 5 + 2 * gap
            regular_food = {tuple(cell) for cell in regular["food"]}
            exception_food = {tuple(cell) for cell in exception["food"]}
            self.assertEqual(regular_food - exception_food, {(station, 1)})
            self.assertEqual(exception_food - regular_food, {(station - 2, 3)})
            prior = sensed_food(exception, [station - 3, 1])
            disclosed = sensed_food(exception, [station - 2, 1])
            self.assertNotIn({"x": station, "y": 1, "food": False}, prior)
            self.assertNotIn({"x": station - 2, "y": 3, "food": True}, prior)
            self.assertIn({"x": station, "y": 1, "food": False}, disclosed)
            self.assertIn({"x": station - 2, "y": 3, "food": True}, disclosed)

    def test_generation_and_validation_are_deterministic_and_isolated(self):
        original = make_case(gap=7, exception=True, rough_cost=140, decision_fee=0)
        self.assertEqual(original, make_case(gap=7, exception=True, rough_cost=140, decision_fee=0))
        validated = validate_case(original)
        validated["food"][0][0] = 100
        validated["private_metadata"]["station_columns"].append(100)
        self.assertEqual(original["food"][0], [1, 1])
        self.assertEqual(len(original["private_metadata"]["station_columns"]), 5)
        one, two = get_case(), get_case()
        one["food"].clear()
        self.assertTrue(two["food"])

    def test_validator_rejects_malformed_physics(self):
        case = get_case()
        mutations = [
            ("schema", "wrong"), ("width", case["width"] + 1), ("height", True),
            ("food", [[0, 0]]), ("food", [[1, 1], [1, 1]]),
            ("start", [True, 1]), ("goal", case["start"]),
            ("capacity", 0), ("initial_energy", 1001), ("decision_fee", -1),
            ("batch_limit", 5), ("sensor_radius", 0), ("horizon", False),
            ("movement_costs", {"plain": 100, "rough": 99}),
            ("initial_costs", {"plain": 100, "rough": 151}),
            ("public_cost_bounds", {"plain": [100, 100], "rough": [150, 100]}),
            ("landmarks", [{"position": [0, 0], "label": "station"}]),
            ("private_metadata", {"not_finite": float("nan")}),
        ]
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                altered = copy.deepcopy(case)
                altered[key] = value
                with self.assertRaises(ValueError):
                    validate_case(altered)
        altered = copy.deepcopy(case)
        altered["hidden_extra_field"] = True
        with self.assertRaises(ValueError):
            validate_case(altered)

    def test_generator_rejects_invalid_parameters(self):
        for kwargs in ({"gap": True}, {"gap": 2}, {"exception": 1}, {"rough_cost": 151},
                       {"decision_fee": -1}, {"case_id": ""}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                make_case(**kwargs)
        with self.assertRaises(ValueError):
            get_case("unregistered")


if __name__ == "__main__":
    unittest.main()
