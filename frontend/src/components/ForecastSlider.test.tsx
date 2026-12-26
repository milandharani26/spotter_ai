import { act, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'

import { heatmap } from '../test/fixtures'
import { ForecastSlider, PLAY_INTERVAL_MS } from './ForecastSlider'

function Harness({
  hours = heatmap().hours,
  loading = false,
}: {
  hours?: string[]
  loading?: boolean
}) {
  const [value, setValue] = useState(0)
  const [visible, setVisible] = useState(true)
  const [playing, setPlaying] = useState(false)
  return (
    <>
      <ForecastSlider
        hours={hours}
        value={value}
        onChange={setValue}
        visible={visible}
        onToggleVisible={setVisible}
        playing={playing}
        onTogglePlaying={setPlaying}
        loading={loading}
      />
      <p data-testid="state">{`${value}|${visible}|${playing}`}</p>
    </>
  )
}

const state = () => screen.getByTestId('state').textContent

describe('ForecastSlider', () => {
  it('labels the hour as an absolute date/time plus offset', () => {
    render(<Harness />)
    const slider = screen.getByRole('slider', { name: 'Hours after departure' })
    fireEvent.change(slider, { target: { value: '5' } })
    expect(state()).toBe('5|true|false')
    expect(screen.getByText('+5h')).toBeInTheDocument()
    expect(slider).toHaveAttribute(
      'aria-valuetext',
      expect.stringContaining('5 hours after departure'),
    )
  })

  it('spans 0–48 hours', () => {
    render(<Harness />)
    const slider = screen.getByRole('slider')
    expect(slider).toHaveAttribute('min', '0')
    expect(slider).toHaveAttribute('max', '48')
  })

  it('toggles the heatmap', () => {
    render(<Harness />)
    fireEvent.click(screen.getByRole('switch'))
    expect(state()).toBe('0|false|false')
  })

  it('plays through the hours and stops at the end', () => {
    vi.useFakeTimers()
    render(<Harness hours={heatmap(3).hours} />)
    fireEvent.click(screen.getByRole('button', { name: 'Play forecast animation' }))
    act(() => vi.advanceTimersByTime(PLAY_INTERVAL_MS))
    expect(state()).toBe('1|true|true')
    // Reaching the last hour stops playback in the same update.
    act(() => vi.advanceTimersByTime(PLAY_INTERVAL_MS))
    expect(state()).toBe('2|true|false')
    act(() => vi.advanceTimersByTime(PLAY_INTERVAL_MS * 3))
    expect(state()).toBe('2|true|false')
    vi.useRealTimers()
  })

  it('is disabled while the forecast loads', () => {
    render(<Harness hours={[]} loading />)
    expect(screen.getByRole('slider')).toBeDisabled()
    expect(screen.getByText('Loading 48 h forecast…')).toBeInTheDocument()
  })
})
