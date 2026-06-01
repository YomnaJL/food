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
  it('should return correctly formatted HTML for typical string inputs', () => {
    const props = {
      name: 'Food Truck',
      hours: '9am - 5pm',
      address: '123 Main St',
    };
    const expected =
      '<div class="marker-title">Food Truck</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>9am - 5pm</span>' +
      '<h4>Address</h4>' +
      '<span>123 Main St</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should handle empty string values gracefully', () => {
    const props = {
      name: '',
      hours: '',
      address: '',
    };
    const expected =
      '<div class="marker-title"></div>' +
      '<h4>Operating Hours</h4>' +
      '<span></span>' +
      '<h4>Address</h4>' +
      '<span></span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should convert undefined properties to the string "undefined"', () => {
    const props = {
      name: undefined,
      hours: undefined,
      address: undefined,
    };
    const expected =
      '<div class="marker-title">undefined</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>undefined</span>' +
      '<h4>Address</h4>' +
      '<span>undefined</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should convert null properties to the string "null"', () => {
    const props = {
      name: null,
      hours: null,
      address: null,
    };
    const expected =
      '<div class="marker-title">null</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>null</span>' +
      '<h4>Address</h4>' +
      '<span>null</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should coerce non‑string primitive values to strings', () => {
    const props = {
      name: 123,
      hours: 0,
      address: false,
    };
    const expected =
      '<div class="marker-title">123</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>0</span>' +
      '<h4>Address</h4>' +
      '<span>false</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should throw a TypeError when called with null instead of an object', () => {
    expect(() => formatHTMLforMarker(null)).toThrow(TypeError);
  });

  it('should throw a TypeError when called with undefined instead of an object', () => {
    expect(() => formatHTMLforMarker(undefined)).toThrow(TypeError);
  });
});
