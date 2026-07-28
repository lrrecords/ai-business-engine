import { render, screen } from '@testing-library/react'
import App from './App'

describe('App routes', () => {
  it('renders command center shell and primary navigation', async () => {
    render(<App />)

    expect(await screen.findByRole('heading', { name: 'Command Center' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Approvals' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Portfolio' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Trading' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Audit' })).toBeInTheDocument()
  })
})
