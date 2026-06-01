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

describe('Sidebar.generateGeoJSON', () => {
  let ref;

  beforeEach(() => {
    jest.clearAllMocks();
    ref = React.createRef();
    // Sidebar requires a `map` prop but generateGeoJSON doesn't use it.
    render(React.createElement(Sidebar, { ref: ref, map: {} }));
  });

  it('creates a FeatureCollection with correctly mapped features', () => {
    const markers = [
      {
        name: 'Taco Truck',
        hours: '10am-8pm',
        address: '123 Main St',
        location: { latitude: '34.0522', longitude: '-118.2437' },
      },
      {
        name: 'Burger Bus',
        hours: '11am-9pm',
        address: '456 Oak Ave',
        location: { latitude: '40.7128', longitude: '-74.0060' },
      },
    ];

    const geoJSON = ref.current.generateGeoJSON(markers);

    // Top‑level structure
    expect(geoJSON).toHaveProperty('type', 'FeatureCollection');
    expect(Array.isArray(geoJSON.features)).toBe(true);
    expect(geoJSON.features).toHaveLength(2);

    // First feature
    const f0 = geoJSON.features[0];
    expect(f0).toHaveProperty('type', 'Feature');
    expect(f0).toHaveProperty('properties');
    expect(f0.properties).toMatchObject({
      name: 'Taco Truck',
      hours: '10am-8pm',
      address: '123 Main St',
      'point-color': '253,237,57,1',
    });
    expect(f0.geometry).toMatchObject({
      type: 'Point',
      coordinates: [parseFloat('-118.2437'), parseFloat('34.0522')],
    });

    // Second feature
    const f1 = geoJSON.features[1];
    expect(f1.properties).toMatchObject({
      name: 'Burger Bus',
      hours: '11am-9pm',
      address: '456 Oak Ave',
      'point-color': '253,237,57,1',
    });
    expect(f1.geometry.coordinates).toEqual([
      -74.006,
      40.7128,
    ]);
  });

  it('returns an empty FeatureCollection when given an empty marker list', () => {
    const geoJSON = ref.current.generateGeoJSON([]);
    expect(geoJSON).toEqual({
      type: 'FeatureCollection',
      features: [],
    });
  });
});

describe('Sidebar.plotOnMap', () => {
  let mockMap;
  let ref;
  const mockResults = {
    trucks: [
      {
        name: 'VendorA',
        branches: [
          {
            location: { latitude: '10', longitude: '20' },
            schedule: '9-5',
            hours: '9-5',
            address: 'Addr1',
          },
          {
            location: { latitude: '11', longitude: '21' },
            schedule: '10-6',
            hours: '10-6',
            address: 'Addr2',
          },
        ],
      },
      {
        name: 'VendorB',
        branches: [
          {
            location: { latitude: '12', longitude: '22' },
            schedule: '8-4',
            hours: '8-4',
            address: 'Addr3',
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
    // inject the result data the method expects
    act(() => {
      ref.current.setState({ results: mockResults, firstLoad: false });
    });
  });

  it('adds only the usual geojson source/layer when no vendor is supplied', async () => {
    act(() => {
      ref.current.plotOnMap();
    });

    // expectations for layer removal
    expect(mockMap.removeLayer).toHaveBeenCalledWith('trucks');
    expect(mockMap.removeSource).toHaveBeenCalledWith('trucks');
    expect(mockMap.removeLayer).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeSource).toHaveBeenCalledWith('trucks-highlight');

    // addSource should be called once for "trucks"
    const trucksCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks');
    expect(trucksCall).toBeDefined();
    const trucksData = trucksCall[1].data;
    // total markers = 3
    expect(trucksData.features).toHaveLength(3);

    // highlight source should NOT be added
    const highlightCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks-highlight');
    expect(highlightCall).toBeUndefined();

    // layer addition for trucks
    expect(mockMap.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks', type: 'circle' })
    );
  });

  it('adds separate usual and highlight geojson sources/layers when a vendor is supplied', async () => {
    act(() => {
      ref.current.plotOnMap('VendorA');
    });

    // removal calls remain the same
    expect(mockMap.removeLayer).toHaveBeenCalledWith('trucks');
    expect(mockMap.removeSource).toHaveBeenCalledWith('trucks');
    expect(mockMap.removeLayer).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeSource).toHaveBeenCalledWith('trucks-highlight');

    // verify usual source contains only non‑VendorA markers (1 feature)
    const trucksCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks');
    expect(trucksCall).toBeDefined();
    const trucksData = trucksCall[1].data;
    expect(trucksData.features).toHaveLength(1);
    // the remaining marker should belong to VendorB
    expect(trucksData.features[0].properties.name).toBe('VendorB');

    // verify highlight source contains VendorA markers (2 features)
    const highlightCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks-highlight');
    expect(highlightCall).toBeDefined();
    const highlightData = highlightCall[1].data;
    expect(highlightData.features).toHaveLength(2);
    highlightData.features.forEach(f => {
      expect(f.properties.name).toBe('VendorA');
    });

    // both layers should be added
    expect(mockMap.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks', type: 'circle' })
    );
    expect(mockMap.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks-highlight', type: 'circle' })
    );
  });
});

describe('Sidebar.handleSearch', () => {
  const request = require('superagent');

  let mockEnd;
  const mockMap = {
    getLayer: jest.fn(),
    removeLayer: jest.fn(),
    getSource: jest.fn(),
    removeSource: jest.fn(),
    addSource: jest.fn().mockReturnThis(),
    addLayer: jest.fn().mockReturnThis(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
    mockEnd = jest.fn();
    request.get.mockReturnValue({ end: mockEnd });
  });

  it('submits the form, fetches results and renders the results area on success', async () => {
    const mockResponse = {
      body: {
        hits: 2,
        locations: 1,
        trucks: [{ name: 'Taco Truck', branches: [] }],
      },
    };
    mockEnd.mockImplementationOnce((cb) => cb(null, mockResponse));

    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);

    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);
    fireEvent.change(input, { target: { value: 'taco' } });
    expect(input).toHaveValue('taco');

    const plotSpy = jest.spyOn(ref.current, 'plotOnMap').mockImplementation(() => {});

    fireEvent.click(screen.getByRole('button', { name: /search!/i }));

    const heading = await screen.findByText(/Found/i);
    expect(heading).toBeInTheDocument();

    expect(request.get).toHaveBeenCalledWith('/search?q=taco');
    expect(plotSpy).toHaveBeenCalled();
  });

  it('shows an alert when the fetch fails', async () => {
    global.alert = jest.fn();
    mockEnd.mockImplementationOnce((cb) => cb(new Error('fail'), null));

    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);

    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);
    fireEvent.change(input, { target: { value: 'burger' } });
    expect(input).toHaveValue('burger');

    fireEvent.click(screen.getByRole('button', { name: /search!/i }));

    // allow the async callback to run
    await new Promise(process.nextTick);

    expect(global.alert).toHaveBeenCalledWith('error in fetching response');
    expect(screen.queryByText(/Found/i)).not.toBeInTheDocument();
  });
});

describe('Sidebar.onChange', () => {
  let mockMap;

  beforeEach(() => {
    // Reset any previous mock state
    jest.clearAllMocks?.();
    mockMap = {
      getLayer: jest.fn(),
      removeLayer: jest.fn(),
      getSource: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
  });

  it('updates the input value when the user types', () => {
    render(<Sidebar map={mockMap} />);
    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);
    fireEvent.change(input, { target: { value: 'pizza' } });
    expect(input).toHaveValue('pizza');
  });

  it('updates the input value when onChange is invoked programmatically via ref', () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    act(() => {
      ref.current.onChange({ target: { value: 'sushi' } });
    });
    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);
    expect(input).toHaveValue('sushi');
  });
});

describe('Sidebar.handleHover', () => {
  let mockMap;
  let mockAddSource;
  let mockAddLayer;
  let mockRemoveLayer;
  let mockRemoveSource;
  let mockGetLayer;
  let mockGetSource;
  let ref;

  const mockResults = {
    trucks: [
      {
        name: 'TestVendor',
        branches: [
          {
            location: { longitude: '10', latitude: '20' },
            schedule: '9-5',
            hours: '9-5',
            address: '123 Main St',
          },
        ],
      },
      {
        name: 'OtherVendor',
        branches: [
          {
            location: { longitude: '30', latitude: '40' },
            schedule: '10-6',
            hours: '10-6',
            address: '456 Side Rd',
          },
        ],
      },
    ],
  };

  beforeEach(() => {
    jest.clearAllMocks();

    mockAddSource = jest.fn().mockReturnThis();
    mockAddLayer = jest.fn().mockReturnThis();
    mockRemoveLayer = jest.fn();
    mockRemoveSource = jest.fn();
    mockGetLayer = jest.fn().mockReturnValue(false);
    mockGetSource = jest.fn().mockReturnValue(false);

    mockMap = {
      addSource: mockAddSource,
      addLayer: mockAddLayer,
      removeLayer: mockRemoveLayer,
      removeSource: mockRemoveSource,
      getLayer: mockGetLayer,
      getSource: mockGetSource,
    };

    ref = React.createRef();
    // Render the component once per test with fresh refs
    render(<Sidebar ref={ref} map={mockMap} />);
    // Force component into a state where results are available
    act(() => {
      ref.current.setState({ results: mockResults, firstLoad: false });
    });
  });

  it('calls plotOnMap with the provided vendor name and adds highlight layer', async () => {
    // Spy on the internal plotOnMap to ensure it is invoked with the correct argument
    const plotSpy = jest.spyOn(ref.current, 'plotOnMap');

    act(() => {
      ref.current.handleHover('TestVendor');
    });

    expect(plotSpy).toHaveBeenCalledTimes(1);
    expect(plotSpy).toHaveBeenCalledWith('TestVendor');

    // After plotOnMap runs, a highlight source/layer should be added
    expect(mockAddSource).toHaveBeenCalledWith(
      'trucks-highlight',
      expect.objectContaining({ type: 'geojson' })
    );
    expect(mockAddLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks-highlight' })
    );
  });

  it('calls plotOnMap without a vendor name and does not add highlight layer', async () => {
    const plotSpy = jest.spyOn(ref.current, 'plotOnMap');

    act(() => {
      ref.current.handleHover(undefined);
    });

    expect(plotSpy).toHaveBeenCalledTimes(1);
    expect(plotSpy).toHaveBeenCalledWith(undefined);

    // No highlight source/layer should be added when vendor is undefined
    const highlightSourceCalls = mockAddSource.mock.calls.filter(
      (call) => call[0] === 'trucks-highlight'
    );
    const highlightLayerCalls = mockAddLayer.mock.calls.filter(
      (call) => call[0].id === 'trucks-highlight'
    );

    expect(highlightSourceCalls).toHaveLength(0);
    expect(highlightLayerCalls).toHaveLength(0);
  });
});
