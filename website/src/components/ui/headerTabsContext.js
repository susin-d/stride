import { createContext } from 'react'

/**
 * DOM node in the topbar where PageTemplate places its `tabs`.
 * Null when there is no free slot (the header already shows hub tabs),
 * in which case the tabs stay at the top of the page.
 */
export const HeaderTabsContext = createContext(null)
