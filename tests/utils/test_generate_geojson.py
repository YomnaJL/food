import pytest
from unittest.mock import patch, MagicMock
import requests
import json
from pathlib import Path
from utils.generate_geojson import getData, convertData, writeToFile

@patch('utils.generate_geojson.requests')
def test_getData_success(mock_requests):
    expected_data = [{'id': 42, 'value': 'answer'}]
    mock_requests.get.return_value.json.return_value = expected_data

    result = getData('http://example.com/api')
    assert result == expected_data
    mock_requests.get.assert_called_once_with('http://example.com/api')

@patch('utils.generate_geojson.requests')
def test_getData_raises_exception(mock_requests):
    mock_requests.get.side_effect = Exception('network failure')

    with pytest.raises(Exception) as exc_info:
        getData('http://example.com/bad')
    assert 'network failure' in str(exc_info.value)

def test_convertData_happy_path():
    data = [
        {
            "longitude": "-122.42",
            "latitude": "37.77",
            "applicant": "Truck A",
            "fooditems": " tacos",
            "address": "123 St",
        },
        {
            "longitude": "-122.43",
            "latitude": "37.78",
            "applicant": "Truck B",
            "fooditems": " burritos",
            "address": "456 Ave",
        },
        {
            "longitude": "-122.44",
            "latitude": "37.79",
        },
    ]
    result = convertData(data)
    assert isinstance(result, list)
    assert len(result) == 3

    f0 = result[0]
    assert f0["type"] == "Feature"
    assert f0["geometry"]["type"] == "Point"
    assert f0["geometry"]["coordinates"] == [-122.42, 37.77]
    props0 = f0["properties"]
    assert props0["name"] == "Truck A"
    assert props0["marker-symbol"] == "restaurant"
    assert props0["marker-size"] == "medium"
    assert props0["marker-color"] == "#CC0033"
    assert props0["fooditems"] == " tacos"
    assert props0["address"] == "123 St"

    f2 = result[2]
    assert f2["properties"]["name"] == ""
    assert f2["properties"]["fooditems"] == ""
    assert f2["properties"]["address"] == ""

def test_convertData_custom_symbol_and_size():
    data = [{"longitude": "-1", "latitude": "2", "applicant": "X"}]
    result = convertData(data, msymbol="cafe", msize="large")
    prop = result[0]["properties"]
    assert prop["marker-symbol"] == "cafe"
    assert prop["marker-size"] == "large"

def test_convertData_missing_coordinates_and_falsey_values():
    # Data includes an entry with zero coordinates (which are truthy strings),
    # a valid entry, and an entry missing both latitude and longitude.
    data = [
        {
            "longitude": "0",
            "latitude": "0",
            "applicant": "Zero Truck",
            "fooditems": "",
            "address": "",
        },
        {
            "longitude": "-122.1",
            "latitude": "37.1",
            "applicant": "Valid Truck",
            "fooditems": "sandwich",
            "address": "100 Main St",
        },
        {
            "applicant": "No Coords Truck",
            "fooditems": "salad",
            "address": "200 Oak Ave",
        },
    ]

    result = convertData(data)

    # The function should skip the entry lacking latitude/longitude but keep the
    # entry with zero values because the strings "0" are truthy.
    assert isinstance(result, list)
    assert len(result) == 2

    # First feature corresponds to the zero‑coordinate entry.
    f0 = result[0]
    assert f0["type"] == "Feature"
    assert f0["geometry"]["type"] == "Point"
    assert f0["geometry"]["coordinates"] == [0.0, 0.0]
    props0 = f0["properties"]
    assert props0["name"] == "Zero Truck"
    assert props0["fooditems"] == ""
    assert props0["address"] == ""

    # Second feature corresponds to the valid entry.
    f1 = result[1]
    assert f1["geometry"]["coordinates"] == [-122.1, 37.1]
    props1 = f1["properties"]
    assert props1["name"] == "Valid Truck"
    assert props1["fooditems"] == "sandwich"
    assert props1["address"] == "100 Main St"

def test_writeToFile_happy_path(tmp_path, capsys):
    # Arrange
    from utils.generate_geojson import writeToFile
    import json

    sample_feature = {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [1.23, 4.56],
        },
        "properties": {
            "name": "Test Restaurant",
            "marker-symbol": "restaurant",
            "marker-size": "medium",
            "marker-color": "#CC0033",
            "fooditems": "sandwiches, coffee",
            "address": "123 Test St",
        },
    }
    data = [sample_feature]
    out_file = tmp_path / "test.geojson"

    # Act
    writeToFile(data, str(out_file))
    captured = capsys.readouterr()

    # Assert stdout
    assert "Geojson generated" in captured.out

    # Assert file contents
    with open(out_file, "r") as f:
        payload = json.load(f)

    expected = {
        "type": "FeatureCollection",
        "crs": {
            "type": "name",
            "properties": {
                "name": "urn:ogc:def:crs:OGC:1.3:CRS84"
            },
        },
        "features": data,
    }
    assert payload == expected

def test_writeToFile_empty_data(tmp_path, capsys):
    # Arrange
    from utils.generate_geojson import writeToFile
    import json

    data = []
    out_file = tmp_path / "empty.geojson"

    # Act
    writeToFile(data, str(out_file))
    captured = capsys.readouterr()

    # Assert stdout
    assert "Geojson generated" in captured.out

    # Assert file contents for empty feature list
    with open(out_file, "r") as f:
        payload = json.load(f)

    assert payload["type"] == "FeatureCollection"
    assert payload["features"] == []
    # CRS should still be present and unchanged
    assert payload["crs"]["type"] == "name"
    assert payload["crs"]["properties"]["name"] == "urn:ogc:def:crs:OGC:1.3:CRS84"
