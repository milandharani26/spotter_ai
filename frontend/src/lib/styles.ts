import clsx from 'clsx'

/** Shared text-input styling (focus ring, invalid state via aria-invalid). */
export const inputClass = clsx(
  'block w-full rounded-lg border-0 bg-white px-3 py-2 text-sm text-zinc-900 shadow-xs',
  'ring-1 ring-inset ring-zinc-200 placeholder:text-zinc-400 transition',
  'hover:ring-zinc-300 focus:ring-2 focus:ring-accent focus:outline-none',
  'aria-[invalid=true]:ring-red-400',
)
