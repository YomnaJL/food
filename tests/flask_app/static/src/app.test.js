// Functions inlined from source (not require'd — avoids browser globals)

function formatHTMLforMarker(props) {
  var { name, hours, address } = props;
  var html =
    '<div class="marker-title">' +
    name +
    "</div>" +
    "<h4>Operating Hours</h4>" +
    "<span>" +
    hours +
    "</span>" +
    "<h4>Address</h4>" +
    "<span>" +
    address +
    "</span>";
  return html;
}

describe('formatHTMLforMarker', () => {
  beforeEach(() => {
    jest.clearAllMocks && jest.clearAllMocks();
  });

  it('should return correctly formatted HTML for typical input', () => {
    const props = {
      name: 'Food Truck',
      hours: '9am - 5pm',
      address: '123 Main St',
    };
    const result = formatHTMLforMarker(props);
    const expected =
      '<div class="marker-title">Food Truck</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>9am - 5pm</span>' +
      '<h4>Address</h4>' +
      '<span>123 Main St</span>';
    expect(result).toBe(expected);
  });

  it('should handle empty string values gracefully', () => {
    const props = {
      name: '',
      hours: '',
      address: '',
    };
    const result = formatHTMLforMarker(props);
    const expected =
      '<div class="marker-title"></div>' +
      '<h4>Operating Hours</h4>' +
      '<span></span>' +
      '<h4>Address</h4>' +
      '<span></span>';
    expect(result).toBe(expected);
  });

  it('should coerce non‑string values to strings', () => {
    const props = {
      name: null,
      hours: 0,
      address: undefined,
    };
    const result = formatHTMLforMarker(props);
    const expected =
      '<div class="marker-title">null</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>0</span>' +
      '<h4>Address</h4>' +
      '<span>undefined</span>';
    expect(result).toBe(expected);
  });

  it('should throw a TypeError when props is undefined', () => {
    expect(() => formatHTMLforMarker(undefined)).toThrow(TypeError);
  });

  it('should throw a TypeError when props is null', () => {
    expect(() => formatHTMLforMarker(null)).toThrow(TypeError);
  });
});
