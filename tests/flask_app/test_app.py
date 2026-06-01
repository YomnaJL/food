import pytest
from unittest.mock import patch, MagicMock
import requests
import sys
import json
import time
from elasticsearch import exceptions
from flask_app.app import load_data_in_es, safe_check_index, format_fooditems, check_and_load_index, index, search, about, menu, health, stats, random_truck, filter_trucks

@pytest.fixture
def client():
    from flask_app.app import app
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c

@patch('flask_app.app.es')
@patch('flask_app.app.requests')
def test_load_data_in_es_happy_path(mock_requests, mock_es, capsys):
    # Arrange: mock a non‑empty JSON payload
    mock_requests.get.return_value.json.return_value = [
        {"applicant": "Truck A", "fooditems": "Tacos"},
        {"applicant": "Truck B", "fooditems": "Burgers"}
    ]
    mock_es.index.return_value = {"result": "created"}

    # Act
    from flask_app.app import load_data_in_es
    load_data_in_es()

    # Assert: requests.get called once with the expected URL
    mock_requests.get.assert_called_once_with(
        "http://data.sfgov.org/resource/rqzj-sfat.json"
    )
    # Assert: es.index called for each record with correct arguments
    assert mock_es.index.call_count == 2
    expected_calls = [
        (( ), {"index": "sfdata", "doc_type": "truck", "id": 0, "body": {"applicant": "Truck A", "fooditems": "Tacos"}}),
        (( ), {"index": "sfdata", "doc_type": "truck", "id": 1, "body": {"applicant": "Truck B", "fooditems": "Burgers"}}),
    ]
    actual_calls = [
        (call.args, call.kwargs) for call in mock_es.index.mock_calls
    ]
    assert actual_calls == expected_calls

    # Assert: printed output mentions loading and total count
    captured = capsys.readouterr().out
    assert "Loading data in elasticsearch ..." in captured
    assert "Total trucks loaded:  2" in captured

@patch('flask_app.app.es')
@patch('flask_app.app.requests')
def test_load_data_in_es_requests_exception_propagates(mock_requests, mock_es):
    # Arrange: simulate a network failure
    mock_requests.get.side_effect = Exception("network failure")

    from flask_app.app import load_data_in_es

    # Act / Assert: the exception should bubble up
    with pytest.raises(Exception) as excinfo:
        load_data_in_es()
    assert "network failure" in str(excinfo.value)

    # Ensure Elasticsearch client was never touched
    assert not mock_es.index.called

@patch('flask_app.app.es')
@patch('flask_app.app.requests')
def test_load_data_in_es_elasticsearch_exception_propagates(mock_requests, mock_es):
    # Arrange: valid data but Elasticsearch index call fails
    mock_requests.get.return_value.json.return_value = [{"applicant": "Truck X", "fooditems": "Pizza"}]
    mock_es.index.side_effect = Exception("elasticsearch error")

    from flask_app.app import load_data_in_es

    # Act / Assert: the exception should propagate
    with pytest.raises(Exception) as excinfo:
        load_data_in_es()
    assert "elasticsearch error" in str(excinfo.value)

    # Verify that the request to fetch data was performed
    mock_requests.get.assert_called_once()

@patch('flask_app.app.es')
@patch('flask_app.app.requests')
def test_load_data_in_es_empty_dataset(mock_requests, mock_es, capsys):
    # Arrange: API returns an empty list
    mock_requests.get.return_value.json.return_value = []
    mock_es.index.return_value = {"result": "created"}

    from flask_app.app import load_data_in_es
    load_data_in_es()

    # No index calls should occur
    assert mock_es.index.call_count == 0

    # Output should report zero trucks loaded
    captured = capsys.readouterr().out
    assert "Total trucks loaded:  0" in captured

@patch('flask_app.app.es')
def test_safe_check_index_happy_path(mock_es):
    # Simulate index existing
    mock_es.indices.exists.return_value = True

    from flask_app.app import safe_check_index

    result = safe_check_index('sfdata')
    assert result is True
    mock_es.indices.exists.assert_called_once_with(index='sfdata')

@patch('flask_app.app.es')
@patch('flask_app.app.time')
def test_safe_check_index_retry_returns_none(mock_time, mock_es):
    # First call raises ConnectionError, second call returns False
    from flask_app.app import exceptions

    mock_es.indices.exists.side_effect = [
        exceptions.ConnectionError('connection lost'),
        False,
    ]

    from flask_app.app import safe_check_index

    result = safe_check_index('sfdata')
    # Because the function does not return the recursive call, result is None
    assert result is None
    # Verify that sleep was called with exponential backoff (2**1 = 2 seconds)
    mock_time.sleep.assert_called_once_with(2)
    # Ensure the exists method was called twice (first raise, then succeed)
    assert mock_es.indices.exists.call_count == 2

@patch('flask_app.app.es')
@patch('flask_app.app.time')
@patch('flask_app.app.sys')
def test_safe_check_index_exhaust_retries_exits(mock_sys, mock_time, mock_es):
    # Always raise ConnectionError so the function eventually hits max retries
    from flask_app.app import exceptions

    mock_es.indices.exists.side_effect = exceptions.ConnectionError('boom')
    # Make sys.exit raise SystemExit so we can capture it
    mock_sys.exit.side_effect = SystemExit(1)

    from flask_app.app import safe_check_index

    with pytest.raises(SystemExit) as exc_info:
        safe_check_index('sfdata', retry=6, max_retry=5)
    assert exc_info.value.code == 1
    mock_sys.exit.assert_called_once_with(1)

def test_format_fooditems_no_colon():
    from flask_app.app import format_fooditems
    assert format_fooditems("tacos") == ["tacos"]

def test_format_fooditems_cold_truck_prefix():
    from flask_app.app import format_fooditems
    result = format_fooditems("Cold Truck: tacos, burritos")
    # cold truck detected, prefix removed, remaining part stripped and lower‑cased
    assert result == ["tacos, burritos"]

def test_format_fooditems_multiple_sections_with_cold_truck():
    from flask_app.app import format_fooditems
    result = format_fooditems("Cold Truck: tacos: burritos")
    # after splitting on ':' we get three parts, first is cold truck → drop it
    assert result == ["tacos", "burritos"]

def test_format_fooditems_extra_spaces_and_mixed_case():
    from flask_app.app import format_fooditems
    result = format_fooditems("  Cold   Truck :  Pizza ,  Pasta ")
    # internal extra spaces mean the exact substring "cold truck" is not found,
    # so the full list (both parts) is returned, each stripped and lower‑cased
    assert result == ["cold   truck", "pizza ,  pasta"]

def test_format_fooditems_without_cold_truck_multiple_parts():
    from flask_app.app import format_fooditems
    result = format_fooditems("Food: Pizza, Pasta")
    # no cold truck prefix → all parts are returned
    assert result == ["food", "pizza, pasta"]

def test_format_fooditems_empty_string():
    from flask_app.app import format_fooditems
    assert format_fooditems("") == [""]

def test_format_fooditems_leading_colon():
    from flask_app.app import format_fooditems
    result = format_fooditems(":apple:banana")
    # first element is empty string, not a cold truck, so whole list is kept
    assert result == ["", "apple", "banana"]

@patch('flask_app.app.load_data_in_es')
@patch('flask_app.app.safe_check_index')
def test_check_and_load_index_index_exists(mock_safe, mock_load):
    mock_safe.return_value = True
    from flask_app.app import check_and_load_index
    check_and_load_index()
    mock_safe.assert_called_once_with('sfdata')
    mock_load.assert_not_called()

@patch('flask_app.app.load_data_in_es')
@patch('flask_app.app.safe_check_index')
def test_check_and_load_index_index_missing(mock_safe, mock_load, capsys):
    mock_safe.return_value = False
    from flask_app.app import check_and_load_index
    check_and_load_index()
    captured = capsys.readouterr()
    assert "Index not found..." in captured.out
    mock_safe.assert_called_once_with('sfdata')
    mock_load.assert_called_once()

def test_index_success(client):
    response = client.get('/')
    assert response.status_code == 200

@patch('flask_app.app.es')
def test_test_es_success(mock_es, client):
    # Simulate a successful call to es.cat.indices()
    mock_es.cat.indices.return_value = "green\nyellow\n"
    response = client.get('/debug')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["msg"] == "green\nyellow\n"

@patch('flask_app.app.es')
def test_test_es_failure(mock_es, client):
    # Simulate an exception when calling es.cat.indices()
    mock_es.cat.indices.side_effect = Exception('down')
    response = client.get('/debug')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to reach ES"

@patch('flask_app.app.es')
def test_search_happy_path(mock_es, client):
    # Mock Elasticsearch response with three hits, one missing location
    mock_es.search.return_value = {
        'hits': {
            'hits': [
                {
                    '_source': {
                        'applicant': 'Truck A',
                        'fooditems': 'Burgers: Fries',
                        'location': {'latitude': '37.7749', 'longitude': '-122.4194'},
                        'dayshours': '9am-5pm',
                        'schedule': 'Mon-Fri',
                        'address': '123 Street'
                    }
                },
                {
                    '_source': {
                        'applicant': 'Truck B',
                        'fooditems': 'COLD TRUCK: Ice Cream',
                        'location': {'latitude': '37.7750', 'longitude': '-122.4195'},
                        'address': '456 Avenue'
                    }
                },
                {
                    '_source': {
                        'applicant': 'Truck C',
                        'fooditems': 'Tacos'
                        # No location field – should be ignored
                    }
                }
            ]
        }
    }

    response = client.get('/search?q=anything')
    assert response.status_code == 200
    data = response.get_json()
    # Top‑level keys
    assert data['status'] == 'success'
    assert data['hits'] == 2
    assert data['locations'] == 2
    # Verify trucks list
    assert isinstance(data['trucks'], list)
    assert len(data['trucks']) == 2

    # Helper to locate a truck entry by name
    def get_truck(name):
        for t in data['trucks']:
            if t['name'] == name:
                return t
        return None

    truck_a = get_truck('Truck A')
    assert truck_a is not None
    assert truck_a['fooditems'] == ['burgers', 'fries']
    assert truck_a['drinks'] is False
    assert len(truck_a['branches']) == 1
    branch_a = truck_a['branches'][0]
    assert branch_a['hours'] == '9am-5pm'
    assert branch_a['schedule'] == 'Mon-Fri'
    assert branch_a['address'] == '123 Street'
    assert branch_a['location']['coordinates'] == [-122.4194, 37.7749]

    truck_b = get_truck('Truck B')
    assert truck_b is not None
    assert truck_b['fooditems'] == ['ice cream']
    assert truck_b['drinks'] is True
    assert len(truck_b['branches']) == 1
    branch_b = truck_b['branches'][0]
    assert branch_b['hours'] == 'NA'
    assert branch_b['schedule'] == 'NA'
    assert branch_b['address'] == '456 Avenue'
    assert branch_b['location']['coordinates'] == [-122.4195, 37.7750]

@patch('flask_app.app.es')
def test_search_missing_query(mock_es, client):
    response = client.get('/search')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'failure'
    assert data['msg'] == 'Please provide a query'
    # Ensure Elasticsearch was never called
    assert not mock_es.search.called

@patch('flask_app.app.es')
def test_search_es_error(mock_es, client):
    mock_es.search.side_effect = Exception('elasticsearch down')
    response = client.get('/search?q=any')
    assert response.status_code == 500
    data = response.get_json()
    assert data['status'] == 'failure'
    assert data['msg'] == 'error in reaching elasticsearch'

def test_about_success(client):
    response = client.get('/about')
    assert response.status_code == 200

def test_about_direct_call():
    from flask_app.app import about, app
    with app.test_request_context('/about'):
        result = about()
        assert isinstance(result, str)

@patch('flask_app.app.es')
def test_menu_success(mock_es, client):
    # Mock Elasticsearch search response with several fooditems strings
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {"_source": {"fooditems": "Burgers: Fries, Soda"}},
                {"_source": {"fooditems": "Burgers: Fries, Hot Dog"}},
                {"_source": {"fooditems": "Tacos: Salsa, Guacamole"}}
            ]
        }
    }

    response = client.get("/menu?format=json")
    assert response.status_code == 200

    data = response.get_json()
    assert data["status"] == "success"
    # there are 7 distinct items after processing
    assert data["total_unique_items"] == 7
    assert data["showing"] == 7

    expected_menu = [
        {"name": "Burgers", "count": 2, "trucks": 2},
        {"name": "Fries", "count": 2, "trucks": 2},
        {"name": "Soda", "count": 1, "trucks": 1},
        {"name": "Hot Dog", "count": 1, "trucks": 1},
        {"name": "Tacos", "count": 1, "trucks": 1},
        {"name": "Salsa", "count": 1, "trucks": 1},
        {"name": "Guacamole", "count": 1, "trucks": 1}
    ]

    assert data["menu_list"] == expected_menu

@patch('flask_app.app.es')
def test_menu_error(mock_es, client):
    # Simulate an exception when Elasticsearch is queried
    mock_es.search.side_effect = Exception("boom")

    response = client.get("/menu?format=json")
    assert response.status_code == 500

    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to retrieve menu items"
    # Ensure the original exception message is propagated in the error field
    assert "boom" in data["error"]

@patch('flask_app.app.es')
def test_health_success(mock_es, client):
    # Simulate a healthy Elasticsearch cluster
    mock_es.cluster.health.return_value = {"status": "green"}
    response = client.get('/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["service"] == "SF Food Trucks API"
    assert data["elasticsearch"] == "connected"

@patch('flask_app.app.es')
def test_health_failure(mock_es, client):
    # Simulate Elasticsearch throwing an exception
    mock_es.cluster.health.side_effect = Exception('cluster down')
    response = client.get('/health')
    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "unhealthy"
    assert data["service"] == "SF Food Trucks API"
    assert data["elasticsearch"] == "disconnected"

@patch('flask_app.app.es')
def test_stats_success(mock_es, client):
    # Mock Elasticsearch aggregation response
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 42},
            "total_locations": {"value": 128}
        }
    }

    response = client.get("/stats?format=json")
    assert response.status_code == 200

    data = json.loads(response.data)
    assert data["status"] == "success"
    assert data["total_trucks"] == 42
    assert data["total_locations"] == 128
    assert data["index"] == "sfdata"

@patch('flask_app.app.es')
def test_stats_error(mock_es, client):
    # Simulate Elasticsearch failure
    mock_es.search.side_effect = Exception("ELASTICSEARCH DOWN")

    response = client.get("/stats?format=json")
    assert response.status_code == 500

    data = json.loads(response.data)
    assert data["status"] == "failure"
    assert "Unable to retrieve stats" in data["msg"]
    assert "ELASTICSEARCH DOWN" in data["error"]

@patch('flask_app.app.es')
def test_random_truck_success_html(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_source": {
                        "applicant": "Test Truck",
                        "fooditems": "Food: Tacos, Burritos",
                        "address": "123 Test St",
                        "location": {"latitude": "37.77", "longitude": "-122.41"},
                        "dayshours": "9am-5pm",
                        "schedule": "Mon-Fri"
                    }
                }
            ]
        }
    }
    resp = client.get('/random')
    assert resp.status_code == 200
    # HTML response should not be JSON
    assert not resp.is_json

@patch('flask_app.app.es')
def test_random_truck_success_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_source": {
                        "applicant": "Test Truck",
                        "fooditems": "Food: Tacos, Burritos",
                        "address": "123 Test St",
                        "location": {"latitude": "37.77", "longitude": "-122.41"},
                        "dayshours": "9am-5pm",
                        "schedule": "Mon-Fri"
                    }
                }
            ]
        }
    }
    resp = client.get('/random?format=json')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "success"
    truck = data["truck"]
    assert truck["name"] == "Test Truck"
    # format_fooditems splits on ':' and lower‑cases each piece
    assert truck["fooditems"] == ["food", "tacos, burritos"]
    assert truck["address"] == "123 Test St"
    assert truck["hours"] == "9am-5pm"
    assert truck["schedule"] == "Mon-Fri"

@patch('flask_app.app.es')
def test_random_truck_no_trucks_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "total": 0,
            "hits": []
        }
    }
    resp = client.get('/random?format=json')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "No trucks found"

@patch('flask_app.app.es')
def test_random_truck_exception_json(mock_es, client):
    mock_es.search.side_effect = Exception("boom")
    resp = client.get('/random?format=json')
    assert resp.status_code == 500
    data = resp.get_json()
    assert data["status"] == "failure"
    assert "Unable to get random truck" in data["msg"]

@patch('flask_app.app.es')
def test_filter_trucks_missing_cuisine_json(mock_es, client):
    app = client.application
    with app.test_request_context('/filter?format=json'):
        resp = filter_trucks()
        # view may return a tuple (response, status) or a Response object
        if isinstance(resp, tuple):
            response, status = resp
        else:
            response = resp
            status = response.status_code
        assert status == 400
        assert response.get_json() == {
            "status": "failure",
            "msg": "Please provide a cuisine parameter"
        }
        mock_es.search.assert_not_called()

@patch('flask_app.app.es')
def test_filter_trucks_success_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "applicant": "Vendor A",
                        "fooditems": "Tacos:Beef",
                        "location": {"latitude": 37.0, "longitude": -122.0},
                        "dayshours": "9am-5pm",
                        "address": "123 Main St"
                    }
                },
                {
                    "_source": {
                        "applicant": "Vendor A",
                        "fooditems": "Tacos:Beef",
                        "location": {"latitude": 37.0, "longitude": -122.0}
                    }
                },
                {
                    "_source": {
                        "applicant": "Vendor B",
                        "fooditems": "Pizza",
                        "location": {"latitude": 38.0, "longitude": -123.0},
                        "dayshours": "10am-4pm",
                        "address": "456 Oak Ave"
                    }
                }
            ]
        }
    }

    app = client.application
    with app.test_request_context('/filter?cuisine=tacos&format=json'):
        resp = filter_trucks()
        if isinstance(resp, tuple):
            response, status = resp
        else:
            response = resp
            status = response.status_code
        assert status == 200

        data = response.get_json()
        assert data["status"] == "success"
        assert data["cuisine"] == "tacos"
        assert isinstance(data["trucks"], list)
        assert data["count"] == 2

        vendor_a = next(v for v in data["trucks"] if v["name"] == "Vendor A")
        vendor_b = next(v for v in data["trucks"] if v["name"] == "Vendor B")

        assert vendor_a["fooditems"] == ["tacos", "beef"]
        assert vendor_b["fooditems"] == ["pizza"]

        assert len(vendor_a["branches"]) == 2
        assert len(vendor_b["branches"]) == 1

        for branch in vendor_a["branches"] + vendor_b["branches"]:
            assert set(branch.keys()) == {"hours", "address", "location"}
            assert isinstance(branch["location"], dict)

@patch('flask_app.app.es')
def test_filter_trucks_es_error_json(mock_es, client):
    mock_es.search.side_effect = Exception("boom")

    app = client.application
    with app.test_request_context('/filter?cuisine=tacos&format=json'):
        resp = filter_trucks()
        if isinstance(resp, tuple):
            response, status = resp
        else:
            response = resp
            status = response.status_code
        assert status == 500
        data = response.get_json()
        assert data["status"] == "failure"
        assert data["msg"] == "Unable to filter trucks"
        assert "boom" in data["error"]
