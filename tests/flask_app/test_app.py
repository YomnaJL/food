import pytest
from unittest.mock import patch, MagicMock
import requests
import sys
import time
import importlib
from elasticsearch import exceptions
from flask_app.app import load_data_in_es, safe_check_index, format_fooditems, check_and_load_index, index, search, about, menu, health, stats, random_truck, filter_trucks

@pytest.fixture
def client():
    from flask_app.app import app
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c

@patch('flask_app.app.requests')
@patch('flask_app.app.es')
def test_load_data_in_es_success(mock_es, mock_requests, capsys):
    # Prepare mock response from requests
    mock_requests.get.return_value.json.return_value = [
        {"field": "value1"},
        {"field": "value2"},
    ]
    # Mock Elasticsearch index method
    mock_es.index.return_value = {"result": "created"}

    # Call the function under test
    load_data_in_es()

    # Verify prints
    out = capsys.readouterr().out
    assert "Loading data in elasticsearch ..." in out
    assert "Total trucks loaded:  2" in out

    # Verify Elasticsearch indexing calls
    assert mock_es.index.call_count == 2
    mock_es.index.assert_any_call(index="sfdata", doc_type="truck", id=0, body={"field": "value1"})
    mock_es.index.assert_any_call(index="sfdata", doc_type="truck", id=1, body={"field": "value2"})

@patch('flask_app.app.requests')
@patch('flask_app.app.es')
def test_load_data_in_es_requests_error(mock_es, mock_requests):
    # Simulate a request failure
    mock_requests.get.side_effect = Exception("network failure")

    with pytest.raises(Exception) as exc_info:
        load_data_in_es()
    assert "network failure" in str(exc_info.value)

@patch('flask_app.app.requests')
@patch('flask_app.app.es')
def test_load_data_in_es_es_error(mock_es, mock_requests):
    # Mock successful request but Elasticsearch indexing failure
    mock_requests.get.return_value.json.return_value = [{"field": "value"}]
    mock_es.index.side_effect = Exception("elasticsearch error")

    with pytest.raises(Exception) as exc_info:
        load_data_in_es()
    assert "elasticsearch error" in str(exc_info.value)

@patch('flask_app.app.es')
def test_safe_check_index_happy_path(mock_es):
    import importlib
    mod = importlib.import_module('flask_app.app')
    mock_es.indices.exists.return_value = True

    result = mod.safe_check_index('sfdata')
    assert result is True
    mock_es.indices.exists.assert_called_once_with(index='sfdata')

@patch('flask_app.app.time')
@patch('flask_app.app.es')
def test_safe_check_index_retry_success(mock_es, mock_time):
    import importlib
    mod = importlib.import_module('flask_app.app')
    # First call raises a connection error, second call succeeds
    mock_es.indices.exists.side_effect = [
        exceptions.ConnectionError('boom'),
        True
    ]

    result = mod.safe_check_index('sfdata')
    # Current implementation does not return the recursive call's value
    assert result is None
    assert mock_es.indices.exists.call_count == 2
    mock_time.sleep.assert_called_once_with(2)  # 2**retry where retry == 1

@patch('flask_app.app.sys')
@patch('flask_app.app.es')
def test_safe_check_index_exceeds_max_retry(mock_es, mock_sys):
    import importlib
    mod = importlib.import_module('flask_app.app')
    # Force the function to hit the max_retry guard
    mock_es.indices.exists.side_effect = exceptions.ConnectionError('boom')
    mock_sys.exit.side_effect = SystemExit(1)

    with pytest.raises(SystemExit) as excinfo:
        mod.safe_check_index('sfdata', retry=7, max_retry=6)
    assert excinfo.value.code == 1
    # Should not attempt to call Elasticsearch when aborting immediately
    mock_es.indices.exists.assert_not_called()

def test_format_fooditems_without_cold_truck():
    from flask_app.app import format_fooditems
    input_str = "Tacos: Burritos: Salsa"
    result = format_fooditems(input_str)
    # Expect all parts lower‑cased and stripped, full list returned
    assert result == ["tacos", "burritos", "salsa"]

def test_format_fooditems_with_cold_truck_prefix():
    from flask_app.app import format_fooditems
    input_str = "Cold Truck: Ice Cream: Soda"
    result = format_fooditems(input_str)
    # The leading "cold truck" marker should be removed
    assert result == ["ice cream", "soda"]

def test_format_fooditems_cold_truck_case_insensitive_and_spaces():
    from flask_app.app import format_fooditems
    input_str = "   COLD TRUCK  :  coffee :  tea "
    result = format_fooditems(input_str)
    # After strip/lower, “cold truck” is detected and omitted
    assert result == ["coffee", "tea"]

def test_format_fooditems_single_item_no_colon():
    from flask_app.app import format_fooditems
    input_str = "Pizza"
    result = format_fooditems(input_str)
    # No colon means single element list, lower‑cased
    assert result == ["pizza"]

def test_format_fooditems_empty_string():
    from flask_app.app import format_fooditems
    input_str = ""
    result = format_fooditems(input_str)
    # Splitting empty string yields ['']; lower‑casing keeps it empty
    assert result == [""]

@patch('flask_app.app.load_data_in_es')
@patch('flask_app.app.safe_check_index')
def test_check_and_load_index_index_exists(mock_safe, mock_load, capsys):
    # Simulate that the index already exists
    mock_safe.return_value = True

    from flask_app.app import check_and_load_index
    check_and_load_index()

    # safe_check_index should be called once with the expected index name
    mock_safe.assert_called_once_with('sfdata')
    # load_data_in_es must NOT be called when the index exists
    mock_load.assert_not_called()

    # No "Index not found..." message should be printed
    captured = capsys.readouterr()
    assert "Index not found..." not in captured.out

@patch('flask_app.app.load_data_in_es')
@patch('flask_app.app.safe_check_index')
def test_check_and_load_index_index_missing(mock_safe, mock_load, capsys):
    # Simulate that the index does NOT exist
    mock_safe.return_value = False

    from flask_app.app import check_and_load_index
    check_and_load_index()

    # safe_check_index should be called once with the expected index name
    mock_safe.assert_called_once_with('sfdata')
    # load_data_in_es must be called because the index was missing
    mock_load.assert_called_once()

    # The function should print the "Index not found..." notification
    captured = capsys.readouterr()
    assert "Index not found..." in captured.out

@patch('flask_app.app.render_template')
def test_index_success(mock_render):
    # Arrange: make render_template return a simple string
    mock_render.return_value = 'dummy html'
    # Act
    result = index()
    # Assert: the view returns exactly what render_template produced
    assert result == 'dummy html'
    mock_render.assert_called_once_with('index.html')

@patch('flask_app.app.render_template')
def test_index_calls_render_template_with_correct_template(mock_render):
    mock_render.return_value = ''
    _ = index()
    mock_render.assert_called_once()
    args, _ = mock_render.call_args
    # The first positional argument should be the template name
    assert args[0] == 'index.html'

@patch('flask_app.app.es')
def test_test_es_success(mock_es, client):
    mock_es.cat.indices.return_value = "index list"
    response = client.get('/debug')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["msg"] == "index list"

@patch('flask_app.app.es')
def test_test_es_failure(mock_es, client):
    mock_es.cat.indices.side_effect = Exception('down')
    response = client.get('/debug')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to reach ES"

@patch('flask_app.app.es')
def test_search_missing_query(mock_es, client):
    from flask_app.app import app, search
    with app.test_request_context('/search'):
        response = search()
        data = response.get_json()
    assert data == {"status": "failure", "msg": "Please provide a query"}
    assert response.status_code == 200

@patch('flask_app.app.es')
def test_search_success(mock_es, client):
    from flask_app.app import app, search
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "applicant": "Truck A",
                        "location": {"latitude": "37.77", "longitude": "-122.41"},
                        "fooditems": "Burritos: Tacos",
                        "dayshours": "9-5",
                        "schedule": "daily",
                        "address": "123 St"
                    }
                },
                {
                    "_source": {
                        "applicant": "Truck A",
                        "location": {"latitude": "37.78", "longitude": "-122.42"},
                        "fooditems": "Burritos: Tacos",
                        "dayshours": "9-5",
                        "schedule": "daily",
                        "address": "124 St"
                    }
                },
                {
                    "_source": {
                        "applicant": "Truck B",
                        "location": {"latitude": "37.79", "longitude": "-122.43"},
                        "fooditems": "Cold Truck: Coffee",
                        "dayshours": "10-6",
                        "schedule": "weekends",
                        "address": "125 St"
                    }
                }
            ]
        }
    }
    with app.test_request_context('/search?q=anything'):
        response = search()
        data = response.get_json()
    assert data["status"] == "success"
    assert data["hits"] == 2
    assert data["locations"] == 3
    names = {t["name"] for t in data["trucks"]}
    assert names == {"Truck A", "Truck B"}
    for truck in data["trucks"]:
        if truck["name"] == "Truck A":
            assert len(truck["branches"]) == 2
        if truck["name"] == "Truck B":
            assert len(truck["branches"]) == 1
        assert truck["drinks"] is False

@patch('flask_app.app.es')
def test_search_elasticsearch_error(mock_es, client):
    from flask_app.app import app, search
    mock_es.search.side_effect = Exception("boom")
    with app.test_request_context('/search?q=anything'):
        response = search()
        data = response.get_json()
    assert response.status_code == 500
    assert data["status"] == "failure"
    assert data["msg"] == "error in reaching elasticsearch"

def test_about_success(client):
    response = client.get('/about')
    assert response.status_code == 200

@patch('flask_app.app.es')
def test_menu_success_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {"_source": {"fooditems": "Tacos: Burritos, Tacos"}},
                {"_source": {"fooditems": "Burritos, Pizza"}}
            ]
        }
    }
    response = client.get("/menu?format=json")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["total_unique_items"] == 3
    # Build a lookup for easier assertions
    name_to_count = {item["name"]: item["count"] for item in data["menu_list"]}
    assert name_to_count.get("Tacos") == 2
    assert name_to_count.get("Burritos") == 2
    assert name_to_count.get("Pizza") == 1
    # Ensure the 'showing' field matches number of unique items (max 20)
    assert data["showing"] == 3

@patch('flask_app.app.es')
def test_menu_success_html(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {"_source": {"fooditems": "Hot Dogs: Sausages, Relish"}},
                {"_source": {"fooditems": "Sausages, Mustard"}}
            ]
        }
    }
    response = client.get("/menu")
    # HTML rendering path should return 200 and a text/html content type
    assert response.status_code == 200
    assert "text/html" in response.content_type

@patch('flask_app.app.es')
def test_menu_error_json(mock_es, client):
    mock_es.search.side_effect = Exception("boom")
    response = client.get("/menu?format=json")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Unable to retrieve menu items" in data["msg"]
    assert "boom" in data["error"]

@patch('flask_app.app.es')
def test_health_success(mock_es, client):
    # Mock the Elasticsearch health call to succeed
    mock_es.cluster.health.return_value = {"status": "green"}
    response = client.get('/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["service"] == "SF Food Trucks API"
    assert data["elasticsearch"] == "connected"

@patch('flask_app.app.es')
def test_health_failure(mock_es, client):
    # Mock the Elasticsearch health call to raise an exception
    mock_es.cluster.health.side_effect = Exception('down')
    response = client.get('/health')
    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "unhealthy"
    assert data["service"] == "SF Food Trucks API"
    assert data["elasticsearch"] == "disconnected"

@patch('flask_app.app.es')
def test_stats_success_json(mock_es, client):
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 7},
            "total_locations": {"value": 15}
        }
    }
    response = client.get('/stats?format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["total_trucks"] == 7
    assert data["total_locations"] == 15
    assert data["index"] == "sfdata"

@patch('flask_app.app.es')
def test_stats_success_html(mock_es, client):
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 3},
            "total_locations": {"value": 8}
        }
    }
    response = client.get('/stats')
    assert response.status_code == 200
    # HTML response – ensure we didn't get JSON
    assert 'application/json' not in response.content_type

@patch('flask_app.app.es')
def test_stats_error_json(mock_es, client):
    mock_es.search.side_effect = Exception("Elasticsearch down")
    response = client.get('/stats?format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Unable to retrieve stats" in data["msg"]

@patch('flask_app.app.es')
def test_random_truck_success_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_source": {
                        "applicant": "Test Truck",
                        "fooditems": "Hot Dogs: Sausages",
                        "address": "123 Street",
                        "location": {"latitude": "37.77", "longitude": "-122.42"},
                        "dayshours": "8am-5pm",
                        "schedule": "Mon-Fri"
                    }
                }
            ]
        }
    }

    response = client.get("/random?format=json")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    truck = data["truck"]
    assert truck["name"] == "Test Truck"
    assert truck["fooditems"] == ["hot dogs", "sausages"]
    assert truck["address"] == "123 Street"
    assert truck["location"] == {"latitude": "37.77", "longitude": "-122.42"}
    assert truck["hours"] == "8am-5pm"
    assert truck["schedule"] == "Mon-Fri"

@patch('flask_app.app.es')
def test_random_truck_no_results_json(mock_es, client):
    mock_es.search.return_value = {"hits": {"total": 0, "hits": []}}

    response = client.get("/random?format=json")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "No trucks found"

@patch('flask_app.app.es')
def test_random_truck_exception_json(mock_es, client):
    mock_es.search.side_effect = Exception("boom")

    response = client.get("/random?format=json")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to get random truck"
    assert "error" in data
    assert "boom" in data["error"]

@patch('flask_app.app.es')
def test_filter_trucks_happy_path(mock_es, client):
    # Prepare a fake Elasticsearch response with multiple trucks and vendors
    fake_hits = [
        {
            "_source": {
                "applicant": "Truck A",
                "fooditems": "Pizza: cheese",
                "location": {"latitude": "37.0", "longitude": "-122.0"},
                "dayshours": "10am-2pm",
                "address": "123 Main St"
            }
        },
        {
            "_source": {
                "applicant": "Truck B",
                "fooditems": "Pizza: pepperoni",
                "location": {"latitude": "37.1", "longitude": "-122.1"},
                "dayshours": "11am-3pm",
                "address": "456 Oak Ave"
            }
        },
        {
            # Same vendor as the first one, different branch
            "_source": {
                "applicant": "Truck A",
                "fooditems": "Pizza: cheese",
                "location": {"latitude": "37.2", "longitude": "-122.2"},
                "dayshours": "12pm-4pm",
                "address": "789 Pine Rd"
            }
        }
    ]
    mock_es.search.return_value = {"hits": {"hits": fake_hits}}

    response = client.get('/filter?cuisine=Pizza&format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["cuisine"] == "Pizza"
    # Two unique vendors
    assert data["count"] == 2
    vendors = {truck["name"] for truck in data["trucks"]}
    assert vendors == {"Truck A", "Truck B"}

    for truck in data["trucks"]:
        if truck["name"] == "Truck A":
            # format_fooditems lower‑cases and splits on ':'
            assert truck["fooditems"] == ["pizza", "cheese"]
            # Truck A appears twice, so two branches
            assert len(truck["branches"]) == 2
        if truck["name"] == "Truck B":
            assert truck["fooditems"] == ["pizza", "pepperoni"]
            assert len(truck["branches"]) == 1

def test_filter_trucks_missing_cuisine_param(client):
    response = client.get('/filter?format=json')
    assert response.status_code == 400
    data = response.get_json()
    assert data["status"] == "failure"
    assert "cuisine parameter" in data["msg"]

@patch('flask_app.app.es')
def test_filter_trucks_es_error_returns_500(mock_es, client):
    # Simulate an Elasticsearch connection error that the route catches
    mock_es.search.side_effect = Exception("ES failure")
    response = client.get('/filter?cuisine=Sushi&format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Unable to filter trucks" in data["msg"]
