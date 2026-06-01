import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import '@testing-library/jest-dom';
import Sidebar from '../../../../../flask_app/static/src/components/Sidebar';

jest.mock('superagent', () => ({
  get: jest.fn().mockReturnValue({
    set:   jest.fn().mockReturnThis(),
    query: jest.fn().mockReturnThis(),
    send:  jest.fn().mockReturnThis(),
    end:   jest.fn().mockImplementation((cb) => cb(null, { body: {} })),
  }),
  post: jest.fn().mockReturnValue({
    send:  jest.fn().mockReturnThis(),
    end:   jest.fn().mockImplementation((cb) => cb(null, { body: {} })),
  }),
}));
jest.mock('../../../../../flask_app/static/src/components/Intro', () => () => null);
jest.mock('../../../../../flask_app/static/src/components/Vendor', () => () => null);

// React class component — do NOT inline methods.
// Access methods via: const ref = React.createRef(); render(<Component ref={ref} />); ref.current.method();

describe('Sidebar.fetchResults', () => {
  let mockEnd;
  let request;

  beforeEach(() => {
    jest.clearAllMocks();
    request = require('superagent');
    mockEnd = jest.fn();
    request.get.mockReturnValue({ end: mockEnd });
  });

  const createMockMap = () => {
    const mockMap = {
      getLayer: jest.fn(),
      getSource: jest.fn(),
      removeLayer: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockImplementation(function () {
        return this;
      }),
      addLayer: jest.fn().mockImplementation(function () {
        return this;
      }),
    };
    return mockMap;
  };

  it('successful request updates UI and calls plotOnMap', async () => {
    const mockMap = createMockMap();
    const ref = React.createRef();

    render(<Sidebar ref={ref} map={mockMap} />);

    // set a query string in state
    act(() => {
      ref.current.setState({ query: 'taco' });
    });

    const plotSpy = jest
      .spyOn(ref.current, 'plotOnMap')
      .mockImplementation(() => {});

    // mock successful response body
    const mockBody = {
      hits: 3,
      locations: 2,
      trucks: [
        {
          name: 'Truck1',
          branches: [
            {
              location: { latitude: '10', longitude: '20' },
              schedule: '9-5',
              hours: '9-5',
              address: '123 Street',
            },
          ],
        },
      ],
    };

    mockEnd.mockImplementationOnce((cb) => cb(null, { body: mockBody }));

    act(() => {
      ref.current.fetchResults();
    });

    expect(request.get).toHaveBeenCalledWith('/search?q=taco');
    const heading = await screen.findByText(/Found/i);
    expect(heading).toBeInTheDocument();
    expect(plotSpy).toHaveBeenCalled();
  });

  it('error response triggers alert and does not render results', async () => {
    global.alert = jest.fn();

    const mockMap = createMockMap();
    const ref = React.createRef();

    render(<Sidebar ref={ref} map={mockMap} />);

    act(() => {
      ref.current.setState({ query: 'burger' });
    });

    mockEnd.mockImplementationOnce((cb) => cb(new Error('fail'), null));

    act(() => {
      ref.current.fetchResults();
    });

    expect(global.alert).toHaveBeenCalledWith('error in fetching response');
    const heading = screen.queryByText(/Found/i);
    expect(heading).not.toBeInTheDocument();
  });
});

describe('Sidebar.generateGeoJSON', () => {
  let ref;

  beforeEach(() => {
    ref = React.createRef();
    render(<Sidebar ref={ref} map={{}} />);
  });

  it('generates a FeatureCollection matching the provided markers', () => {
    const markers = [
      {
        name: 'Vendor A',
        hours: '9-5',
        address: '123 Main St',
        location: { longitude: '-122.4194', latitude: '37.7749' },
      },
      {
        name: 'Vendor B',
        hours: '10-6',
        address: '456 Side Ave',
        location: { longitude: '100', latitude: '0' },
      },
    ];

    const geo = ref.current.generateGeoJSON(markers);

    expect(geo).toEqual({
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          properties: {
            name: 'Vendor A',
            hours: '9-5',
            address: '123 Main St',
            'point-color': '253,237,57,1',
          },
          geometry: {
            type: 'Point',
            coordinates: [-122.4194, 37.7749],
          },
        },
        {
          type: 'Feature',
          properties: {
            name: 'Vendor B',
            hours: '10-6',
            address: '456 Side Ave',
            'point-color': '253,237,57,1',
          },
          geometry: {
            type: 'Point',
            coordinates: [100, 0],
          },
        },
      ],
    });
  });

  it('returns an empty FeatureCollection when given an empty markers array', () => {
    const geo = ref.current.generateGeoJSON([]);
    expect(geo).toEqual({ type: 'FeatureCollection', features: [] });
  });

  it('parses latitude and longitude strings to floating point numbers', () => {
    const markers = [
      {
        name: 'Vendor C',
        hours: '',
        address: '',
        location: { longitude: '0.000001', latitude: '-0.000001' },
      },
    ];

    const geo = ref.current.generateGeoJSON(markers);
    const coords = geo.features[0].geometry.coordinates;

    expect(coords[0]).toBeCloseTo(0.000001);
    expect(coords[1]).toBeCloseTo(-0.000001);
  });
});

describe('Sidebar.plotOnMap', () => {
  let mockMap;
  let ref;

  const mockResults = {
    trucks: [
      {
        name: 'Taco Truck',
        branches: [
          {
            location: { latitude: '40.0', longitude: '-73.0' },
            schedule: '9-5',
            hours: '9-5',
            address: '123 Main',
          },
          {
            location: { latitude: '41.0', longitude: '-74.0' },
            schedule: '10-6',
            hours: '10-6',
            address: '456 Side',
          },
        ],
      },
      {
        name: 'Burger Van',
        branches: [
          {
            location: { latitude: '42.0', longitude: '-75.0' },
            schedule: '11-7',
            hours: '11-7',
            address: '789 Other',
          },
        ],
      },
    ],
  };

  beforeEach(() => {
    jest.clearAllMocks();
    mockMap = {
      getLayer: jest.fn().mockReturnValue(true),
      removeLayer: jest.fn(),
      getSource: jest.fn().mockReturnValue(true),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
    ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    // inject the mocked results so plotOnMap has data to work with
    act(() => {
      ref.current.setState({ results: mockResults, firstLoad: false });
    });
  });

  it('adds only the trucks source/layer when no vendor is provided', () => {
    // invoke without a vendor
    act(() => {
      ref.current.plotOnMap();
    });

    // existing layers/sources should be cleared
    expect(mockMap.getLayer).toHaveBeenCalledWith('trucks');
    expect(mockMap.getLayer).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeLayer).toHaveBeenCalledTimes(2);
    expect(mockMap.getSource).toHaveBeenCalledWith('trucks');
    expect(mockMap.getSource).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeSource).toHaveBeenCalledTimes(2);

    // only the regular trucks source/layer should be added
    expect(mockMap.addSource).toHaveBeenCalledTimes(1);
    const [sourceId, sourceConfig] = mockMap.addSource.mock.calls[0];
    expect(sourceId).toBe('trucks');
    expect(sourceConfig.type).toBe('geojson');
    expect(Array.isArray(sourceConfig.data.features)).toBe(true);
    expect(sourceConfig.data.features).toHaveLength(3); // all markers

    // verify geometry coordinates are parsed as numbers
    sourceConfig.data.features.forEach((f) => {
      expect(typeof f.geometry.coordinates[0]).toBe('number');
      expect(typeof f.geometry.coordinates[1]).toBe('number');
    });

    // only the regular trucks layer should be added
    expect(mockMap.addLayer).toHaveBeenCalledTimes(1);
    const layerConfig = mockMap.addLayer.mock.calls[0][0];
    expect(layerConfig.id).toBe('trucks');
    expect(layerConfig.type).toBe('circle');
    expect(layerConfig.source).toBe('trucks');
  });

  it('adds both trucks and highlight sources/layers when a vendor is specified', () => {
    const vendor = 'Taco Truck';

    act(() => {
      ref.current.plotOnMap(vendor);
    });

    // clear calls first (same expectations as previous test)
    expect(mockMap.getLayer).toHaveBeenCalledWith('trucks');
    expect(mockMap.getLayer).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeLayer).toHaveBeenCalledTimes(2);
    expect(mockMap.getSource).toHaveBeenCalledWith('trucks');
    expect(mockMap.getSource).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeSource).toHaveBeenCalledTimes(2);

    // two sources should be added: usual and highlight
    expect(mockMap.addSource).toHaveBeenCalledTimes(2);
    const usualCall = mockMap.addSource.mock.calls.find((c) => c[0] === 'trucks');
    const highlightCall = mockMap.addSource.mock.calls.find(
      (c) => c[0] === 'trucks-highlight'
    );

    // usual source contains the non‑highlighted marker (Burger Van)
    expect(usualCall).toBeDefined();
    const usualData = usualCall[1];
    expect(usualData.type).toBe('geojson');
    expect(usualData.data.features).toHaveLength(1);
    expect(usualData.data.features[0].properties.name).toBe('Burger Van');

    // highlight source contains the two Taco Truck branches
    expect(highlightCall).toBeDefined();
    const highlightData = highlightCall[1];
    expect(highlightData.type).toBe('geojson');
    expect(highlightData.data.features).toHaveLength(2);
    highlightData.data.features.forEach((f) => {
      expect(f.properties.name).toBe('Taco Truck');
    });

    // two layers should be added: trucks and trucks-highlight
    expect(mockMap.addLayer).toHaveBeenCalledTimes(2);
    const trucksLayer = mockMap.addLayer.mock.calls.find(
      (c) => c[0].id === 'trucks'
    )[0];
    const highlightLayer = mockMap.addLayer.mock.calls.find(
      (c) => c[0].id === 'trucks-highlight'
    )[0];

    expect(trucksLayer.source).toBe('trucks');
    expect(highlightLayer.source).toBe('trucks-highlight');
  });
});

describe('Sidebar.handleSearch', () => {
  let ref;
  let mockMap;

  beforeEach(() => {
    jest.clearAllMocks();
    ref = React.createRef();
    mockMap = {
      getLayer: jest.fn(),
      removeLayer: jest.fn(),
      getSource: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
    render(<Sidebar ref={ref} map={mockMap} />);
  });

  it('prevents default and calls fetchResults when invoked directly', () => {
    const preventDefault = jest.fn();
    const mockEvent = { preventDefault };
    const fetchSpy = jest.spyOn(ref.current, 'fetchResults').mockImplementation(() => {});

    act(() => {
      ref.current.handleSearch(mockEvent);
    });

    expect(preventDefault).toHaveBeenCalledTimes(1);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });

  it('delegates to fetchResults when the form is submitted via the UI', () => {
    const fetchSpy = jest.spyOn(ref.current, 'fetchResults').mockImplementation(() => {});

    // type something into the input to simulate a realistic user flow
    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);
    fireEvent.change(input, { target: { value: 'taco' } });

    // click the submit button which triggers the form's onSubmit
    const button = screen.getByRole('button', { name: /search!/i });
    fireEvent.click(button);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });
});

describe('Sidebar.onChange', () => {
  let mockMap;

  beforeEach(() => {
    mockMap = {
      getLayer: jest.fn(),
      removeLayer: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
  });

  it('updates the input value when the user types', async () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    const input = screen.getByPlaceholderText('Burgers, Tacos or Wraps?');

    fireEvent.change(input, { target: { value: 'tacos' } });

    expect(input).toHaveValue('tacos');
  });

  it('updates the input value when onChange is called programmatically', async () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    const input = screen.getByPlaceholderText('Burgers, Tacos or Wraps?');

    act(() => {
      ref.current.onChange({ target: { value: 'burger' } });
    });

    expect(input).toHaveValue('burger');
  });
});

describe('Sidebar.handleHover', () => {
  let ref;

  beforeEach(() => {
    jest.clearAllMocks();
    ref = React.createRef();
    // Provide a minimal mock map object; plotOnMap will be spied on, so its internals won't run
    render(<Sidebar ref={ref} map={{}} />);
  });

  it('delegates to plotOnMap with the provided vendor name', () => {
    const plotSpy = jest.spyOn(ref.current, 'plotOnMap').mockImplementation(() => {});
    act(() => {
      ref.current.handleHover('TacoTruck');
    });
    expect(plotSpy).toHaveBeenCalledTimes(1);
    expect(plotSpy).toHaveBeenCalledWith('TacoTruck');
  });

  it('delegates to plotOnMap with undefined when no vendor name is given', () => {
    const plotSpy = jest.spyOn(ref.current, 'plotOnMap').mockImplementation(() => {});
    act(() => {
      ref.current.handleHover(undefined);
    });
    expect(plotSpy).toHaveBeenCalledTimes(1);
    expect(plotSpy).toHaveBeenCalledWith(undefined);
  });
});
