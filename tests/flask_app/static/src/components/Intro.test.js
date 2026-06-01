import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import '@testing-library/jest-dom';
import Intro from '../../../../../flask_app/static/src/components/Intro';

describe('Intro', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should render the outer div with class "intro"', () => {
    const { container } = render(<Intro />);
    const outerDiv = container.firstChild;
    expect(outerDiv).toBeInstanceOf(HTMLDivElement);
    expect(outerDiv).toHaveClass('intro');
  });

  it('should render an h3 heading with the text "About"', () => {
    render(<Intro />);
    const heading = screen.getByRole('heading', { level: 3, name: 'About' });
    expect(heading).toBeInTheDocument();
  });

  it('should render the Docker curriculum paragraph with correct link', () => {
    render(<Intro />);
    const link = screen.getByRole('link', { name: /docker curriculum/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute('href', 'http://prakhar.me/docker-curriculum');
  });

  it('should render the backend description paragraph', () => {
    render(<Intro />);
    const paragraph = screen.getByText(
      /The app is built with Flask on the backend and Elasticsearch is the engine powering the search\./i
    );
    expect(paragraph).toBeInTheDocument();
  });

  it('should render the frontend description paragraph', () => {
    render(<Intro />);
    const paragraph = screen.getByText(
      /The frontend is hand-crafted with React and the beautiful maps are courtesy of Mapbox\./i
    );
    expect(paragraph).toBeInTheDocument();
  });

  it('should render the Genius link with correct href', () => {
    render(<Intro />);
    const link = screen.getByRole('link', { name: /Genius/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute('href', 'http://genius.com/Justin-bieber-baby-lyrics');
  });

  it('should render the SF Data link with correct href', () => {
    render(<Intro />);
    const link = screen.getByRole('link', { name: /SF Data/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute(
      'href',
      'https://data.sfgov.org/Economy-and-Community/Mobile-Food-Facility-Permit/rqzj-sfat'
    );
  });
});
