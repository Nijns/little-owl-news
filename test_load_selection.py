import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import generate_gazette as gazette


def run_test(name, ranking, expected_error=None):
    selection = json.loads(
        Path("gazette_selection.json").read_text(encoding="utf-8")
    )

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        selection_file = folder / "selection.json"
        ranking_file = folder / "ranking.json"

        selection_file.write_text(json.dumps(selection), encoding="utf-8")
        ranking_file.write_text(json.dumps(ranking), encoding="utf-8")

        with patch.object(gazette, "SELECTION_FILE", selection_file), \
             patch.object(gazette, "RANKING_FILE", ranking_file):

            if expected_error is None:
                gazette.load_selection()
                print(name, "PASSED")
            else:
                try:
                    gazette.load_selection()
                except ValueError as error:
                    assert expected_error in str(error), str(error)
                    print(name, "PASSED")
                else:
                    raise AssertionError(name + ": invalid input was accepted")

# Load the real ranking data as our starting point.
original_ranking = json.loads(
    Path("gazette_ranking.json").read_text(encoding="utf-8")
)

# Test 1: Valid files.
run_test("TEST 1: Valid files", original_ranking)

# Test 2: Empty story ID.
test_data = json.loads(json.dumps(original_ranking))
test_data["ranking"]["selected"]["sentence_1"] = ""
run_test("TEST 2: Empty story ID", test_data, "No valid story ID")

# Test 3: Duplicate story IDs.
test_data = json.loads(json.dumps(original_ranking))
test_data["ranking"]["selected"]["sentence_2"] = (
    test_data["ranking"]["selected"]["sentence_1"]
)
run_test("TEST 3: Duplicate IDs", test_data, "same story")

# Test 4: Wrong category.
test_data = json.loads(json.dumps(original_ranking))
test_data["ranking"]["selected"]["sentence_1"] = "STORY_016"
run_test(
    "TEST 4: Wrong category",
    test_data,
    "not found in the candidate list"
)

print("ALL TESTS COMPLETED")
