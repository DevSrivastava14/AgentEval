import { useEffect, useRef, useState } from "react"

export function useApi(key, load) {
  const loadRef = useRef(load)
  const [state, setState] = useState({ key, phase: "loading", data: null, message: "" })

  useEffect(() => {
    loadRef.current = load
  })

  if (state.key !== key) {
    setState({ key, phase: "loading", data: null, message: "" })
  }

  useEffect(() => {
    let active = true
    loadRef.current()
      .then((data) => {
        if (active) setState({ key, phase: "ready", data, message: "" })
      })
      .catch((error) => {
        if (active) {
          setState({
            key,
            phase: "error",
            data: null,
            message: error?.message || "The register could not be read.",
          })
        }
      })
    return () => {
      active = false
    }
  }, [key])

  if (state.key !== key) {
    return { phase: "loading", data: null, message: "" }
  }
  return state
}
