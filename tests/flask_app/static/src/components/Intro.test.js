import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import '@testing-library/jest-dom';
import Intro from '../../../../../flask_app/static/src/components/Intro';

describe('Intro', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should render the intro container with class "intro"', () => {
    render(<Intro />);
    const introDiv = document.querySelector('.intro');
    expect(introDiv).not.toBeNull();
    expect(introDiv).toHaveClass('intro');
  });

  it('should render a heading with text "About"', () => {
    render(<Intro />);
    const heading = screen.getByRole('heading', { name: /about/i });
    expect(heading).toBeInTheDocument();
    expect(heading.tagName).toBe('H3');
  });

  it('should contain a paragraph describing the Docker curriculum with correct link', () => {
    render(<Intro />);
    const paragraph = screen.getByText(/this is a fun application built to accompany the/i);
    expect(paragraph).toBeInTheDocument();
    const link = screen.getByRole('link', { name: /docker curriculum/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute('href', 'http://prakhar.me/docker-curriculum');
  });

  it('should contain a paragraph with a link to Genius', () => {
    render(<Intro />);
    const link = screen.getByRole('link', { name: /genius/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute('href', 'http://genius.com/Justin-bieber-baby-lyrics');
  });

  it('should contain a paragraph with a link to SF Data', () => {
    render(<Intro />);
    const link = screen.getByRole('link', { name: /sf data/i });
    expect(link).toBeInTheDocument();
    expect(link).toHaveAttribute('href', 'https://data.sfgov.org/Economy-and-Community/Mobile-Food-Facility-Permit/rqzj-sfat');
  });

  it('should render exactly five paragraph elements', () => {
    render(<Intro />);
    const paragraphs = document.querySelectorAll('.intro p');
    expect(paragraphs.length).toBe(5);
  });
});
