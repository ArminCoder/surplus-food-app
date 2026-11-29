import { createContext, useContext } from 'react'
import type { Coords } from '../../api/user'

export interface UserCtxValue {
  authed: boolean
  coords: Coords | null
  openLogin: () => void
}

export const UserContext = createContext<UserCtxValue>({
  authed: false,
  coords: null,
  openLogin: () => {},
})

export const useUser = () => useContext(UserContext)
