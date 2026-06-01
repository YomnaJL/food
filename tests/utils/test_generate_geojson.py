import pytest
from unittest.mock import patch, MagicMock
import requests
from pathlib import Path
from utils.generate_geojson import getData, convertData, writeToFile

@patch('utils.generate_geojson.requests')
def test_getData_success(mock_requests):
    # Arrange: mock response object with .json() returning a known payload
    expected_payload = [
        {"id": 1, "name": "Alice"},
        {"id": 2, "name": "Bob"},
    ]
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = expected_payload

    # Act
    from utils.generate_geojson import getData
    result = getData("http://example.com/api")

    # Assert
    mock_requests.get.assert_called_once_with("http://example.com/api")
    assert result == expected_payload

@patch('utils.generate_geojson.requests')
def test_getData_propagates_exception(mock_requests):
    # Arrange: make requests.get raise an exception
    mock_requests.get.side_effect = Exception("network failure")

    # Act / Assert
    from utils.generate_geojson import getData
    import pytest
    with pytest.raises(Exception) as exc_info:
        getData("http://example.com/fail")
    assert "network failure" in str(exc_info.value)

def test_convertData_happy_path():
    # Prepare a list with two valid entries containing string coordinates
    data = [
        {
            "longitude": "-122.403",
            "latitude": "37.784",
            "applicant": "Taco Truck",
            "fooditems": "tacos",
            "address": "123 Main St",
        },
        {
            "longitude": " -122.406 ",
            "latitude": " 37.788 ",
            "applicant": "Burger Bus",
            "fooditems": "burgers",
            "address": "456 Oak St",
        },
    ]

    result = convertData(data)

    # Verify overall structure
    assert isinstance(result, list)
    assert len(result) == 2

    # First feature checks
    first = result[0]
    assert first["type"] == "Feature"
    assert first["geometry"]["type"] == "Point"
    # coordinates should be converted to floats and stripped of whitespace
    assert first["geometry"]["coordinates"] == [-122.403, 37.784]
    props = first["properties"]
    assert props["name"] == "Taco Truck"
    assert props["marker-symbol"] == "restaurant"
    assert props["marker-size"] == "medium"
    assert props["marker-color"] == "#CC0033"
    assert props["fooditems"] == "tacos"
    assert props["address"] == "123 Main St"

    # Second feature checks (ensure whitespace handling)
    second = result[1]
    assert second["geometry"]["coordinates"] == [-122.406, 37.788]
    assert second["properties"]["name"] == "Burger Bus"

def test_convertData_excludes_missing_coords():
    # Entries missing either longitude or latitude must be filtered out
    data = [
        {"longitude": "-122.403", "latitude": None, "applicant": "MissingLat"},
        {"longitude": "", "latitude": "37.78", "applicant": "MissingLon"},
        {"longitude": "-122.404", "latitude": "37.779", "applicant": "ValidEntry"},
    ]

    result = convertData(data)

    # Only the fully populated record should survive
    assert len(result) == 1
    assert result[0]["properties"]["name"] == "ValidEntry"
    assert result[0]["geometry"]["coordinates"] == [-122.404, 37.779]

def test_convertData_custom_marker_parameters():
    # Verify that custom msymbol and msize are propagated to the output
    data = [
        {"longitude": "0", "latitude": "0", "applicant": "Simple"},
    ]

    result = convertData(data, msymbol="cafe", msize="large")
    props = result[0]["properties"]
    assert props["marker-symbol"] == "cafe"
    assert props["marker-size"] == "large"
    # Other default fields still present
    assert props["marker-color"] == "#CC0033"
    assert props["name"] == "Simple"

def test_convertData_numeric_coordinate_types():
    # Coordinates may already be numeric; ensure they are handled without error
    data = [
        {"longitude": -122.0, "latitude": 37.0, "applicant": "Numeric"},
    ]

    result = convertData(data)
    assert result[0]["geometry"]["coordinates"] == [-122.0, 37.0]

def test_writeToFile_writes_features_and_prints_message(tmp_path, capsys):
    # Build a single simple feature matching the schema used by convertData
    sample_feature = {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [-122.4, 37.8],
        },
        "properties": {
            "name": "Test Truck",
            "marker-symbol": "restaurant",
            "marker-size": "medium",
            "marker-color": "#CC0033",
            "fooditems": "hot dogs",
            "address": "123 Main St",
        },
    }

    out_file = tmp_path / "single.geojson"
    from utils.generate_geojson import writeToFile  # noqa: E402
    writeToFile([sample_feature], filename=str(out_file))

    with open(out_file, "r") as f:
        raw = f.read()
    json_mod = __import__("json")
    data = json_mod.loads(raw)

    # Top‑level checks
    assert data["type"] == "FeatureCollection"
    assert isinstance(data["features"], list)
    assert len(data["features"]) == 1
    # Feature content should be preserved unchanged
    assert data["features"][0] == sample_feature

    # Ensure the CRS block is present and unchanged
    assert data["crs"] == {
        "type": "name",
        "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"},
    }

    # Confirm the print output
    captured = capsys.readouterr()
    assert "Geojson generated" in captured.out

def test_writeToFile_uses_default_filename_when_not_provided(tmp_path, capsys, monkeypatch):
    # Change working directory to the temporary directory
    monkeypatch.chdir(tmp_path)

    sample_feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0.0, 0.0]},
        "properties": {
            "name": "DefaultName",
            "marker-symbol": "restaurant",
            "marker-size": "medium",
            "marker-color": "#CC0033",
            "fooditems": "",
            "address": "",
        },
    }

    from utils.generate_geojson import writeToFile  # noqa: E402
    writeToFile([sample_feature])  # No filename supplied, should use data.geojson

    default_file = tmp_path / "data.geojson"
    assert default_file.is_file()

    with open(default_file, "r") as f:
        content = f.read()
    json_mod = __import__("json")
    parsed = json_mod.loads(content)

    assert parsed["type"] == "FeatureCollection"
    assert parsed["features"] == [sample_feature]

    captured = capsys.readouterr()
    assert "Geojson generated" in captured.out

def test_writeToFile_overwrites_existing_file(tmp_path, capsys):
    existing_path = tmp_path / "overwrite.geojson"
    # Create a file with bogus content
    with open(existing_path, "w") as f:
        f.write('{"old": "data"}')

    sample_feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [1, 2]},
        "properties": {
            "name": "OverwriteTest",
            "marker-symbol": "restaurant",
            "marker-size": "medium",
            "marker-color": "#CC0033",
            "fooditems": "",
            "address": "",
        },
    }

    from utils.generate_geojson import writeToFile  # noqa: E402
    writeToFile([sample_feature], filename=str(existing_path))

    with open(existing_path, "r") as f:
        new_content = f.read()
    json_mod = __import__("json")
    new_data = json_mod.loads(new_content)

    assert new_data["type"] == "FeatureCollection"
    assert new_data["features"] == [sample_feature]
    captured = capsys.readouterr()
    assert "Geojson generated" in captured.out
